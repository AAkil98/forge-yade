# 0022. Interrupted runs start over: YADE's checkpoints lose CPM's state

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-23
- **Changes:** EXP-12, and with it QUAL-2, §6.5's open question, M1's and M2's
  roadmap items, M2's first pass criterion, M3's third, and §13.2 (ROAD-3).
  The run-directory contract, `docs/interfaces/run-directory.md`: §1 and
  §4 to §6

## Context

EXP-12 has long runs save a checkpoint and resume from it. §6.5 left one
question to M1: does resuming from YADE's `O.save` and `O.load` match an
uninterrupted run bit for bit?

A throwaway script tried it on 2026-12-23, on the Mac, with a complete run of
M1's pilot at -1/s (19,101 steps; replicate 3 of the 50 mm cube). It repeated
the run, saving it at three points in both of YADE's formats, then resumed
each save in a new process.

- **The script itself changes nothing.** With saving but no loading, the
  repeat matches the stored run to the byte.
- **A resumed run is wrong, not just different.** In the first row after
  loading, 100 steps on, the axial stress is off by:

  | Loaded at step | Where in the test | Off by |
  |---|---|---|
  | 5,701 | on the way up | 16% |
  | 14,301 | just before the peak | 26% |
  | 18,501 | after the peak | 23% |

  It doesn't recover. A run that reloaded its own checkpoints at the first
  two points peaked at 6.86 MPa instead of 7.38 MPa.
- **The format makes no difference.** Binary and XML files give the same
  wrong rows.
- **The cause is in YADE.** `CpmPhys`, CPM's state of a contact, holds its
  shear strain, plastic shear strain and largest strain so far (`epsT`,
  `epsTPl`, `kappaD`) in members that YADE doesn't save
  (`pkg/dem/ConcretePM.hpp`). They're zero after a load. Every contact's shear
  force restarts from nothing, and damaged contacts heal. Two bonded spheres
  are enough to show it.
- **We can't put them back.** Python can read them, but not set them.
- **YADE hasn't fixed it.** Its `master` branch had the same code on
  2026-12-23, and a search of its issues found no report.

So far forge has never resumed a run: the launcher starts an interrupted one
over (decision 0012).

## Decision

1. **An interrupted run starts over.** This is what the launcher does
   already. Its earlier attempt is set aside in `attempts/`.
2. **No run may resume from a checkpoint until a simulation test shows that,
   with its contact model, a resumed run matches an uninterrupted one bit for
   bit.** CPM fails this in the pinned YADE. "Should match", with resumed runs
   marked, isn't enough: a resumed run has the same run ID as an uninterrupted
   one, so it must have the same results.
3. **Checkpoints aren't built at M2.** Nothing could use them (ROAD-2).
   EXP-12 keeps the rules they'd follow, for a contact model that passes.
4. **Before M3, the project lead decides whether the cluster's runs need to
   resume,** once their length and the scheduler's limits are known (§13.2).

## Alternatives considered

- **Patch YADE** so that it saves these members. It looks like a small
  change, but it means building YADE ourselves instead of installing Ubuntu's
  package (ENV-1's Choice), a new environment, and making every run again.
  Worth it once runs are long enough to need it.
- **Reload the checkpoint in the uninterrupted run too,** so that both take
  the same path. They do match then, to the byte, but both are wrong.
- **Resume, and mark the run,** as EXP-12 allowed: the mark says that a
  result may differ slightly. This one is off by a quarter.
- **Recompute the lost state from what is saved:** Python can't set it, and
  the saved forces don't determine it.
- **Freeze the whole process** (CRIU) rather than YADE's scene: it needs
  privileges that clusters rarely give, and it ties a run to one machine.

## Consequences

- An interruption costs up to the whole of the runs under way. M1's take 2.5
  to 5 minutes each.
- On a cluster, a run must fit within the scheduler's time limit. Long runs
  would be the reason to patch YADE.
- The provenance field `resumed` stays, and is always false. The name
  `checkpoint/` stays reserved in the run directory. No schema changes, so no
  run goes stale.
- A YADE upgrade that saves this state has to pass the test in point 2 before
  any run resumes.
- M1's criterion 5 has its first answer.
