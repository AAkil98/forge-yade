# 0031. A kind of test is a folder with three files

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** a new contract, `docs/interfaces/test-plugin.md` (ARCH-10). The
  graphical interface's specification: APP-37, §4.3, and §4.5's question 2,
  answered. QUAL-11's check, which now covers that specification too. The
  project spec's own edits wait in section 6 of it (decision 0029)

## Context

Compression is written into six files besides its own, and every new kind of
test would need the same edits. The interface's specification makes tests
plugins (APP-9), and sketches their three files. Before either side is built,
the contract has to say exactly what's in them (ARCH-10).

It has to hold compression without changing it: M1's runs must come out the same
to the byte (APP-38), and the stored ones must stay readable (ARCH-11). It also
has to hold tests that forge doesn't have yet, and tests that others write.

## Decision

1. **`test.toml` says everything that forms, plots and tables need,** so nobody
   has to run a script to know what a test is. It adds to the sketch a short
   label for each value, the curve's axes, and groups of settings, which
   compression has already (`platens`).
2. **`loading.py` decides what happens, and forge runs YADE's steps.** The
   script is one function. It asks forge to advance and to record, so the step
   limit holds for every test, and snapshots will come without touching any
   plugin.
3. **`results.py` turns a curve into numbers, and says which settings clash**
   (the project lead, 2026-12-26). It never sees steps or times, so a lab's
   curve can go through it.
4. **forge's own plugins are in `catalog/tests/`,** with the other definitions
   that studies refer to by name (ARCH-5). They're loaded from their folder like
   a user's, not imported as part of forge's package.
5. **A run's fingerprint covers `loading.py`, and the names of the measures in
   their order.** APP-37 names only the script, but the columns of `series.csv`
   follow that order.
6. **Runs keep the form they have.** M1's inputs already name each setting as a
   plugin does, so there's no new format version, and no ID changes because of
   the form.
7. **`test.toml` names its version,** unlike the configs in git (ARCH-11): users
   keep plugins elsewhere, and send them to each other. Version 1 is a draft
   until bending has used it.

## Alternatives considered

- **forge runs the whole loop,** and a plugin only sets up, measures and says
  when to stop: less to write for compression. But a test in stages, such as
  confining a specimen and then shearing it, would have to keep track of its
  stage between calls.
- **The script runs YADE itself,** as most YADE scripts do: the most familiar.
  But then each script has to remember the step limit and the snapshots, and
  forge can't tell when one forgets.
- **Settings as a Python class,** as today: checks of any kind, in one place.
  But describing a test would then run its code (APP-36).
- **A small language for checks between settings,** in `test.toml`: the app
  could check as the user types. A function in `results.py` needs no new
  language, and the app asks forge instead.
- **Plugins inside forge's package:** simpler to import. But a user's can't be
  there, so there would be two ways to load one.

## Consequences

- Nothing uses the contract yet. Compression moves next, in a unit of its own.
- Compression's plugin makes M1's stored runs stale, as decision 0029 says.
- The app needs `forge` to check settings against each other, and can't do it
  alone.
- **A plugin from a stranger isn't contained yet:** it has no network, but it
  could write into the data store. It doesn't matter while forge's own are the
  only ones, and has to be solved before 1.1 (the contract's §8).
- `tools/check_spec.py` reads both specifications, and lists 35 of the app's
  requirements as cited by no test. That's what's left to build.
