# 0012. The launcher: how YADE is started, and how a simulation ends

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-20
- **Changes:** the run-directory contract, `docs/interfaces/run-directory.md`:
  its contents (§1) gain `outcome.json`, which isn't an output, and §4 and
  §5 say how the launcher reads a simulation's end. The run-directory
  schemas gain `Outcome`. Version 1 of the run directory is still a draft
  (decision 0008), so neither needs a new version (ROAD-3). The spec's
  repo layout (§5.3) names the entry YADE starts: wording only

## Context

`forge run` launches YADE on packing and run directories, then writes each
one's `provenance.json` or `failure.json` (run-directory.md §4 and §5). The
simulation side can already generate a packing (`sim/packing.py`) and carry
out a run (`sim/run.py`), raising `FailedError` with a reason, a step and a
message when one fails (EXP-11). Three things aren't settled:

- **Neither has a command line:** nothing says how YADE is started on a
  directory.
- **How the launcher learns how a simulation ended.** The provenance record
  needs the steps run and the YADE version (REPRO-7), and `failure.json`
  needs a `FailedError`'s reason, message and step. The simulation may write
  only into its own directory (ARCH-2).
- **A blow-up in CPM aborts YADE** before any check in our code can see it,
  so the simulation can't report it (`sim/protocols/uniaxial_compression.py`).

Probes in the pinned arm64 environment image on 2026-12-20:

- `yade [options] script.py [arguments]` runs the script with `sys.argv`
  set to the script and its arguments, and exits with the script's
  `sys.exit` status. An exception the script doesn't catch prints a
  traceback, and YADE exits with 1. `-j N` sets the number of threads.
  `yade.config.version` is `2026.1.0`.
- YADE writes nothing into its working folder. It writes a temporary
  folder into `TMPDIR`, and IPython's history, a SQLite file, into `HOME`.
  The containers set both to `/tmp`, so processes running at once would
  share one history file.
- A launcher that starts YADE directly sees an abort as return code -6
  (SIGABRT). Through a shell it's 134, as the probes of 2026-12-19 saw. CPM's
  blow-up prints "Verification `!isnan(sigmaN)` failed" before it aborts.
- git works inside the container, on the mounted repo.
- On arm64, `/proc/cpuinfo` holds no model name, only the CPU's implementer
  and part codes (`0x61`, `0x000`), and `lscpu` gives "Apple" and "-".

## Decision

1. **One entry.** YADE starts `sim/__main__.py`, which dispatches:

   ```sh
   yade -j<threads> -n -x <package>/sim/__main__.py packing <packing-dir>
   yade -j<threads> -n -x <package>/sim/__main__.py run <run-dir> <packing-dir>
   ```

   `<threads>` is the numerical settings' `threads`: the packing method's,
   or the run's (REPRO-5). The launcher also sets `OMP_NUM_THREADS` to it.
   `sim/packing.py` and `sim/run.py` stay modules that the entry calls.
2. **Each YADE process gets a fresh temporary folder** as its working
   folder, `HOME` and `TMPDIR`, which the launcher deletes once the process
   has ended. Its other environment variables are the container's.
   Standard output and error both go to the directory's `log.txt`.
3. **The run reads its packing by ID and checksum** (ARCH-2): before
   loading `packing.npz`, it checks the bytes it read against the checksum
   in the packing directory's `provenance.json`. A packing that isn't
   complete, or doesn't match, fails the run with `error`. The launcher
   records the same checksum in the run's provenance.
4. **`outcome.json`.** As its last act, the entry writes how the simulation
   ended into the directory, through a temporary file it renames: the YADE
   version, the steps run, and, if a `FailedError` stopped it, its reason,
   message and step. It then exits with 0 if the simulation ran to its end,
   and 1 if it failed. `outcome.json` isn't an output (REPRO-4): it holds no
   result, and stays in the directory like `log.txt` (DATA-4).
5. **How the launcher reads the end,** in this order:

   | YADE ended | `outcome.json` | The launcher records |
   |---|---|---|
   | with 0 | no failure, and the outputs are there: `series.csv` for a run, `packing.npz` for a packing | complete: `provenance.json` |
   | with 1 | a failure | failed, with its reason, message and step |
   | killed by SIGABRT | none | failed, `non-finite`, if `log.txt` shows a failed check of `isnan` or `isinf`; otherwise `error` |
   | any other way | any | failed, `error`, naming the exit status or signal, with the last line of `log.txt` |

   A blow-up recorded from the log has no step: YADE aborts before the
   script can say which.
6. **Interruption.** On SIGINT or SIGTERM, the launcher stops its YADE
   processes, records nothing for them, and removes its claims, so they
   are interrupted (run-directory.md §2). The next launcher starts them
   over, from a checkpoint once checkpoints exist (EXP-12, M2).
7. **The provenance record's own fields** (REPRO-7), measured by the
   launcher in the container: the commit and whether there were
   uncommitted changes, from git (REPRO-9); the start and end times around
   the YADE process; the CPU as `/proc/cpuinfo`'s model name or, where it
   has none, its implementer and part codes; logical CPUs the process may
   use; the memory from `/proc/meminfo`; the kernel from `uname`.
8. **`forge run <study> [--jobs N] [--retry-failed] [--rerun-stale]`.**
   It plans the study (EXP-5), then makes the packings its runs need, then
   the runs, with at most N YADE processes at once (EXP-9, EXP-10; N is 1
   by default). By default it runs only new runs. `--retry-failed` also
   retries failed ones (run-directory.md §5), and `--rerun-stale` runs the
   current code's version of stale ones, into new directories (EXP-7). A
   run whose packing failed waits for `--retry-failed`. It exits with 1 if
   any packing or run failed, and refuses to run in the dev image
   (REPRO-1, QUAL-4).

## Alternatives considered

- **A marker line in the log,** which the launcher parses: no new file, but
  our report would sit among YADE's own output, and the launcher would
  depend on parsing a log.
- **An exit status per reason,** such as 3 for a step limit: no file, but
  a number carries no message or step, and the provenance record would
  still need the steps run and the YADE version from somewhere.
- **A file outside the directory,** at a path passed as an argument: breaks
  ARCH-2.
- **Every SIGABRT as `non-finite`,** as the last handoff suggested: simpler,
  but another abort, such as a failed assertion in YADE, would be
  mislabelled. Reading the log keeps the reason honest; if a YADE upgrade
  rewords its message, blow-ups become `error`, still failed, and the
  simulation test of a blow-up shows it.
- **Entry guards in `sim/run.py` and `sim/packing.py`,** as §5.3 sketches:
  two entries sharing the same ending, written twice.
- **One `HOME` for every process:** concurrent processes would write one
  SQLite history file.

## Consequences

- A run or packing directory holds `outcome.json` from its first ending
  on; an attempt moves to `attempts/<n>/` with it (run-directory.md §5).
- The launcher's unit tests start a stand-in for YADE that plays each row
  of the table above, so the quick tier needs no YADE (ARCH-1). The full
  tier's simulation tests run real YADE through the launcher: a packing
  and a run end to end; the same run in two stores, two processes, with
  the same output checksums (R2, REPRO-10); and a blow-up recorded as
  `non-finite` (EXP-11), with values that a probe finds first.
- A CPM blow-up's `failure.json` has no step.
- §5.3's repo layout names `sim/__main__.py` as the entry YADE starts, and
  `sim/run.py` as one run.
