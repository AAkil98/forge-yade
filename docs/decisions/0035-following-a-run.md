# 0035. The window follows a simulation that is still running

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-28
- **Changes:** the run-directory contract, which gains §1.2 on reading a run
  while it goes on; `sim/recorders.py`, which writes each row at once; the order
  within the second part of decision 0034's point 4

## Context

Decision 0034 builds the window in three parts. The second is starting a study
and watching it. Starting one needs new commands and their contracts (APP-30).
Watching one doesn't: the app reads the files that a simulation writes as it goes
(the graphical interface's specification, §4.1), and those have a contract.

One thing was missing. Python keeps what's written to a file until it has 8 kB,
which is about 120 rows of `series.csv`. In a run of M1's study, which takes about
4 minutes, the curve would have moved only every 16 seconds or so. The contract
didn't say what a reader may rely on meanwhile, either.

## Decision

The project lead agreed on 2026-12-28 to build this before *Start* and *Stop*.

1. **Watching comes first,** then `forge run`'s events and `forge list`, then
   *Start* and *Stop*.
2. **The simulation writes each row of `series.csv` at once.** What the file
   holds in the end doesn't change.
3. **The contract says how to read a run that goes on** (§1.2): whole lines only,
   the folder listed again each time, and the claim before the ending.
4. **The window reads the files again twice a second,** and shows:
   - the newest snapshot, unless the user has gone back or is playing. Then it
     stays there, or at the nearest one left if that one is deleted;
   - the step that the curve has reached, and never a percentage (APP-14);
   - how the run ended: finished, failed and why, or interrupted.
5. **A stress's scale grows while the run goes on,** since nobody knows yet how
   far the stress will go. It takes in every snapshot shown since that stress was
   chosen. When the run ends, it becomes the one that decision 0034 describes.

## What it was based on

Measured on 2026-12-28, on the Mac, with three replicates of `m1-regression` in a
temporary data store, three at once. It's M1's specimen, loaded ten times as fast.

- **The files are the same to the byte** as those made without the change: the
  three `series.csv`, and all of their snapshots.
- **One of the runs was watched from its start to its end,** 19.6 s. The curve
  grew by 3 to 6 rows at each look. forge deleted every second snapshot on the
  way, and no message came up.
- **A look took 8 ms, and 14 at most** (39 looks; the first is the median).
- **A run stopped half way** showed as interrupted at the next look.

## Alternatives considered

- **The commands first,** as the last handoff had it: closer to the order in
  which a user works. But it shows nothing in the window until *Start* exists.
- **Rows written every second instead of at once:** fewer writes. But a run
  makes 5 to 10 rows a second, so there's nothing to save, and it needs a clock
  in the recorder.
- **Being told by the system when a file changes:** no reading in vain. But it
  isn't reliable for files that a container writes, and 8 ms twice a second is
  nothing to speak of.
- **A stress's scale fixed from the start:** it would have to be guessed, or all
  the spheres would soon have the same colour.

## Consequences

- **Every stored run is stale,** since the simulation's code changed. They
  already were, since 0032, and the demo's ten runs are still made again only
  once (0034).
- **A curve cut short by a crash is of more use:** it now has every row up to the
  end, not up to the last 8 kB.
- **A run whose computer or container died** goes on showing as running for up to
  15 minutes, until its claim counts as abandoned (§3).
- **Two looks at a run may show a stress with different scales** while it runs.
  What's written under the scale says which.
