# 0026. Taking over an abandoned claim: the names the launcher relies on

- **Status:** accepted (merging this record is the approval); rule 2 amended by
  0027, which closes the gap below
- **Date:** 2026-12-24
- **Changes:** the run-directory contract, `docs/interfaces/run-directory.md`:
  §3 says how a claim is taken over, as the launcher has done since #33, and
  §1 and §5 mention broken claims. No code or file format changes, so the
  directories stay at version 1 (ROAD-3, ARCH-11)

## Context

The contract said that a launcher takes over an abandoned claim by renaming
`.claim/` to `.claim-broken-<time>/`, and that "rename is atomic, so only one
launcher wins". That isn't enough. Two launchers can both find a claim
abandoned. The first renames it and claims the run. The second, a moment
late, would then rename the first one's new claim, and both would run it.

The launcher (#33) prevents this with rules that only its code stated. Any
other launcher that shares a data store has to follow them too.

## Decision

The contract states the launcher's rules:

1. `<time>` is the abandoned claim's last heartbeat, in nanoseconds, not the
   time of the take-over. So launchers that saw the same abandoned claim all
   choose the same name.
2. The launcher that renamed the claim writes an empty file, `taken-over`,
   into it, then claims the run. A folder can't be renamed onto one that isn't
   empty, so a late launcher's rename fails, and it moves on.
3. A claim without a heartbeat, left by a launcher that stopped right after
   `mkdir`, counts from when its folder was made.
4. A claim's age is measured against a temporary file made in the folder that
   holds the run directories, not in the run's own.
5. A retry leaves broken claims where they are.

## Alternatives considered

- **The time of the take-over as `<time>`,** as the contract could be read:
  every launcher picks its own name, so a late one takes the new claim.
- **A lock file:** the contract uses only `mkdir` and rename because they're
  atomic on local disks and on NFS.

## Consequences

- Tests already cover every rule but the fourth
  (`tests/unit/test_claims.py`).
- **A gap remains,** found while writing this. `taken-over` is written just
  after the rename. If the abandoned claim was empty, its new folder is empty
  until then. If another launcher claims the run in that moment, and a late one
  then renames that claim, both hold the run. It takes a launcher that stopped
  right after `mkdir`, then three others within one file write. Writing
  `taken-over` before the rename would close it. That changes the code, so it's
  left to a unit of its own.
