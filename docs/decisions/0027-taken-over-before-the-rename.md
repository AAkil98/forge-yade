# 0027. A launcher marks an abandoned claim before renaming it

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-24
- **Changes:** decision 0026's rule 2, so §3 of the run-directory contract,
  `docs/interfaces/run-directory.md`, and the launcher. No file format
  changes, so the directories stay at version 1 (ROAD-3, ARCH-11)

## Context

A launcher took over an abandoned claim by renaming it, then writing
`taken-over` into the renamed folder. The file is there because a folder can be
renamed onto an empty one: without it, a late launcher could rename the next
claim onto the first.

Between the two steps, the renamed folder is empty if the claim was. If another
launcher claims the run at that moment, and a late one takes that claim over,
both hold the run. The abandoned claim has to be empty, left by a launcher that
stopped right after `mkdir`. But the launchers that then collide are likely to
start together, as the tasks of a job array do. A unit test that plays this
order of events failed on the old code.

## Decision

The launcher writes `taken-over` into `.claim/` first, then renames it. The
renamed folder is never empty, whatever the claim held.

A late launcher may write `taken-over` into the winner's new claim. The file
does no harm there: nothing reads it, and it goes with the claim.

## Alternatives considered

- **Leave it:** the collision is very unlikely, and can't happen with one
  launcher. But two simulations would write into one directory.
- **Make each claim whole in a folder of its own, then rename it to `.claim/`,**
  so that no claim is ever empty: a claim being released is empty for a moment
  too, so the same collision moves there.

## Consequences

- A launcher that stops between the two steps leaves a claim that counts as
  abandoned again 15 minutes later, from when `taken-over` was written. A test
  covers it.
- If it doesn't stop but freezes there for 15 minutes, on a claim without a
  heartbeat, another launcher can take the run over, and both hold it once the
  first wakes up. That's what the contract already accepts of any launcher:
  after 15 minutes of silence, its claim is abandoned.
