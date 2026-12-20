# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-20, by Claude (the lead closed the session after #33
  merged)
- **main:** 6b34543 (#33, the launcher and `forge run`). This handoff's own
  pull request merges on top of it · **spec:** spec-v1 (ed0c732), amended
  since by decisions 0003 to 0006, 0008, 0010 and 0012. Decision 0007
  amends the host contract; 0008, 0009, 0011 and 0012 amend the
  run-directory contract; 0010 adds the data store contract
- **Milestone:** M1, building. Done since the last handoff:
  - planning: seeds, packing and run IDs, and `forge plan` (#30);
  - decision 0012: how the launcher starts YADE, and how a simulation
    ends (#31);
  - the entry YADE starts, which checks the packing's checksum and writes
    `outcome.json` (#32);
  - the launcher: claims, provenance and failure records, and `forge run`
    (#33).

  M1 can now run a study. What's missing is the study itself, then
  analysis, exhibits and the paper.
- **In flight:** nothing but this handoff
- **Waiting on the lead:**
  - where the data stores are backed up, and how M1's amd64 runs reach
    `forge compare`, each with its own record. Backups are now pressing:
    `forge run` can fill the Mac's store, which would hold the only copy of
    the study's runs;
  - how a study's override of a material value is credited. The question
    is open as a comment thread in the online M1 status report. Claude
    would refuse value overrides on materials;
  - whether to exempt `forge check` from needing a data store, with a
    decision record as 0007 did for `forge test` (Claude would);
  - copying five lessons of this session to the knowledge base (below);
  - removing the amd64 environment image Claude pulled on the Mac
    (3.06 GB);
  - still open from earlier sessions: whether `CLAUDE.md`'s closing step 2
    should say that the handoff names only `main`'s commits, tags and
    pull-request numbers; around 2027-01-17, one more dry-run report of the
    image pruning, then a one-line PR so the weekly run deletes
- **Next**, in the order I'd take them:
  1. **The M1 study's values.** Claude researches CPM values for cellular
     concrete from the literature, with their sources, and proposes them
     for approval. The specimen's size, packing recipe, protocol, numerics,
     replicates and key metrics come with them. Then the study's specimen
     runs once on each architecture, before analysis builds on it (see the
     surprises below).
  2. Then, as the lead's M1 status lists them:
     - the third schema unit: results, exhibit provenance and `paper.toml`;
     - analysis;
     - exhibits and the demo paper;
     - `forge compare` and the amd64 run;
     - the regression reference, with the R2 check moved onto its run;
     - criterion 5's measurements.

     And the smaller items:
     - QUAL-9's references;
     - QUAL-11's uncited tests;
     - import-linter rules;
     - the Podman check;
     - Ctrl-C through `./forge run` in a real terminal;
     - in run-directory.md §3, the broken claim's name (its last heartbeat)
       and its `taken-over` file, as #33 built them.

## Since the last handoff (what git doesn't show)

- **Approved in conversation:**
  - The lead approved splitting unit 5b into three PRs: decision 0012
    (#31), the entry (#32) and the launcher (#33).
  - A failure that leaves no `outcome.json` takes YADE's version from
    `yade --version`, asked once per launcher. Claude proposed it, and the
    lead's "go ahead" approved it.
  - #33's description listed Claude's own choices for review, and the
    lead merged it:
    - `forge run` exits with 1 while any of the study's packings or runs
      has failed, earlier failures included;
    - it exits with 128 plus the signal's number when stopped;
    - a run whose packing isn't complete is "waiting";
    - an abandoned claim is renamed after its last heartbeat;
    - a directory found complete once claimed is tidied, never set aside;
    - the code fields are measured per launch;
    - YADE runs in a session of its own.
  - At the lead's request, the seven YADE lessons of 2026-12-19 are in
    the knowledge base: `performance/debugging-yade-packings-and-cpm.md`,
    commits 8c55201 and d053d80.
  - The M1 status report was refreshed with the `milestone-status` skill.
    It's online, and in `~/code/drafts/` as
    `forge-yade-state-of-M1-6b34543.md` and
    `forge-yade-state-of-M1-latest.md`. The lead has edited
    `forge-yade-state-of-M1.md` there by hand: it is theirs, and new
    reports go beside it.
- **Checked in the pinned images on 2026-12-20:**
  - an aborting YADE returns −6 to a launcher that starts it directly,
    and 134 through a shell (decision 0012). Its log line is
    "Verification `!math::isnan(sigmaN)' failed!", in ANSI colour codes;
  - `yade --version` prints "Yade version: 2026.1.0", which is
    `yade.config.version`;
  - YADE writes nothing to its working folder;
  - the blow-up settings in `tests/simulation/test_entry.py` abort on both
    architectures, in 20 mm and 40 mm cubes, in about 4 s;
  - the 29 simulation tests take 79 s on the Mac and about 133 s in CI. A
    CI job now takes about 3 minutes.
- **How the amd64 probes ran:** the amd64 environment image, pulled by
  digest from `env/images.lock` and run on the Mac with
  `--platform linux/amd64`, under emulation. It reproduced CI's amd64
  failure.
- **Surprises:**
  - **amd64 and arm64 diverge on small specimens.**
    - In a 20 mm cube (about 70 spheres), the platens lost contact by
      step 201 on amd64 but not on arm64. A stress of 0 ended the test
      early, and CI on #32 failed twice before Claude found why.
    - In 40 mm cubes both end the same way. But at the same strain, the
      fast run's final stress was −0.21 MPa on arm64 and −0.42 MPa on
      amd64 (emulated).
    - The values are made up and the specimens tiny, so this proves
      nothing about R3. But criterion 4 is now M1's main risk.
  - **The contract's takeover had a race.** When two launchers took over
    the same abandoned claim, the second could rename the first's new
    claim. Naming the broken claim after its last heartbeat, and writing
    `taken-over` into it, closes the race (`orchestration/claims.py`).
- **Approaches dropped:**
  - Claude's first fix for #32's amd64 failure assumed that the run had
    stopped on its own before step 1001. Emulation showed that the platens
    had lost contact instead. The fix was 40 mm cubes.
- **Honest gaps:**
  - Ctrl-C through `./forge run` with Docker's `-it` is untested; stopping
    is tested in-process only.
  - SLURM fields and claims on NFS wait for M3.
  - `forge run` hasn't run a real study, since none exists.
  - The R2 check runs a study made up for it, not a reference run.
- **For the tests:**
  - `tests/unit/repos.py` makes test git repos; the CLI's and the
    records' tests share it;
  - `tests/unit/stand_in_yade.py` plays YADE in the launcher's unit tests.
    It ends as `STAND_IN_PACKING`, `STAND_IN_RUN` or `STAND_IN` say.
- **Leftovers:**
  - on the Mac: the pinned images, plus the amd64 environment image;
    Podman's VM, never started; the data store `~/data/forge-yade`, still
    empty;
  - on GitHub: the merged branches `m1/planning`, `m1/launcher-record`,
    `m1/launcher-entry` and `m1/launcher`.
- **Still true from before:**
  - run `git config core.hooksPath tools/hooks` on each new clone;
  - only `-j1` runs repeat bit for bit;
  - YADE logs carry a random cookie, so logs stay out of output checksums;
  - use `iterPeriod`, not `realPeriod`;
  - a NaN in CPM's contact law aborts YADE; the launcher records it as
    `non-finite`;
  - spheres reach past the recipe's box by 0.05 mm in a 50 mm cube and up
    to 0.4 mm in a 20 mm one, so small specimens have a long seating stage;
  - timings at `-j1` on arm64:

    | Specimen | Packing | Compression |
    |---|---|---|
    | 30 mm cube, 227 spheres | 4 s | |
    | 40 mm cube, 538 spheres | 10 s | to just past the peak at a strain rate of -1/s: 10 s |
    | 50 mm cube, 1051 spheres | 20 s | to half the peak: 13 s |

  - probes of YADE:
    - run `docker run --rm --network none` on the environment image by
      digest, with the repo mounted read-only at `/forge/repo` and the
      scripts at `/probe`, as
      `sh -c 'cd /tmp && yade -j1 -n -x /probe/<script>.py'`;
    - to import pytest or the test helpers inside YADE, add the tools
      venv's `site-packages` to the end of `PYTHONPATH`;
    - Ruff on a read-only mount needs `RUFF_CACHE_DIR` set to a writable
      folder;
  - for the gate review (ARCH-3, by inspection): `sim/` holds the platens'
    span and half-thickness as geometry constants, justified in decision
    0011 as not changing results;
  - the knowledge base's master copy of `check_spec.py` is behind the
    repo's (the lead's call).

## Lessons for the knowledge base (decision 0004)

Proposed to the lead, not yet copied. Each is written in the repo where it
applies:

1. YADE: a 20 mm CPM specimen can end a compression test differently on
   amd64 and arm64, where 40 mm cubes end it the same way. Size test
   specimens so they don't sit on such an edge, and run the tests on both
   architectures (`tests/simulation/test_entry.py`).
2. YADE: started directly, a YADE that aborts on a NaN returns −6
   (SIGABRT); 134 is 128 + 6, as a shell reports it. The failed check's
   log line carries ANSI colour codes (decision 0012,
   `orchestration/launch.py`).
3. YADE: a blow-up on demand for tests. Compress far faster than any test,
   and check the stops rarely, so nothing ends the test before the forces
   become NaN (`BLOW_UP` in `tests/simulation/test_entry.py`).
4. Any project: a child process started with `start_new_session=True`
   doesn't get the terminal's Ctrl-C, so the parent can stop it and
   record it as interrupted, not failed (`orchestration/launch.py`).
5. Any project: claims made with `mkdir` and taken over by renaming race
   when two takers rename the same abandoned claim. Name the broken claim
   after its last heartbeat, and write a file into it at once: the later
   rename then fails (`orchestration/claims.py`).
