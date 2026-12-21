# 0014. The simulation code's fingerprint counts only the schemas it imports

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-21
- **Changes:** EXP-6, in the spec (§6.3): what the simulation code's
  fingerprint covers, and its verification is unchanged.
  `src/forge_yade/provenance/fingerprint.py` changes with it. Every run
  and packing ID changes, but no real run or packing exists yet (ROAD-3,
  ARCH-11)

## Context

EXP-6 makes a run's ID depend on the fingerprint of its simulation code:
a hash of the files in `sim/` and `schemas/`, less the contact models and
protocols the run doesn't use. When the fingerprint changes, every run
becomes stale (EXP-7), and is re-run on request.

`schemas/` holds every format forge reads or writes (ARCH-10), not only
those of runs. Decision 0013 added the results schema, and the next PR adds
exhibit provenance and `paper.toml`; calibration, lab data and archives
follow at M2 to M5. Each one would change every run's ID, although none of
them can change what a simulation computes. After M1's pilot runs, each
would make them stale, and with them the regression reference and every
study's runs at the time.

The simulation code imports `schemas.base`, `catalog`, `study` and
`run_directory`, which import `ids`. ARCH-9 already says that `sim/`
imports nothing outside `sim/` and `schemas/`.

## Decision

1. **What counts.** The simulation code's fingerprint covers:
   - the files in `sim/`, as before, less the contact models and protocols
     the run doesn't use;
   - the modules of `schemas/` that those files import, directly or
     through each other, with `schemas/__init__.py`, which every such
     import runs.
2. **How imports are found.** The fingerprint reads the counted Python
   files' import statements, wherever they're written: those only type
   checkers read count too, and relative imports are resolved. A name
   imported from a package counts as a module when the package has a
   module of that name. Nothing is imported or run to find them.
3. **Imports from elsewhere are refused.** An import of any other part of
   `forge_yade` from the counted files is an error, since its code could
   reach results unseen. The fingerprint, and so `forge plan`, fails with
   the file and the import named (ARCH-9).
4. **The same for packings.** A packing's fingerprint leaves out every
   contact model and protocol, and so the schemas that only they import.

## Alternatives considered

- **Keep all of `schemas/`:** no reading of imports. But every new format
  would re-run every run, for no change in any result.
- **A fixed list of schema modules, with a test that reads the imports:**
  the same files, but the list is one more thing to keep up to date, and
  the test would have to read the imports anyway.
- **Import the code and ask Python which modules it loaded:** exact for
  imports Python runs, but it misses those only type checkers read, and it
  needs YADE's package to import `sim/`.

## Consequences

- Adding or changing a schema that the simulation code doesn't import
  changes no run or packing ID.
- A schema starts counting the moment the simulation code imports it. That
  changes every fingerprint that now includes it, as any change to the
  simulation code does.
- Code loaded without an import statement, such as through `importlib`,
  would go unseen. The simulation code has none, and reviews of `sim/`
  should keep it that way.
- Every current run and packing ID changes. The data stores hold no real
  runs or packings yet, so nothing is re-run.
