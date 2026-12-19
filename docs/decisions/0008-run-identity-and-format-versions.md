# 0008. Run identity, and the run directory's format version

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-19
- **Changes:** EXP-6 in the spec; the run-directory contract,
  `docs/interfaces/run-directory.md`, its version line and §1 (ROAD-3)

## Context

Writing the schemas of the run and packing directories raised three
questions that the spec and the contract leave open. The answers are costly
to change later: under ARCH-11, changing how resolved inputs are written
changes every run ID, so every run is redone.

1. **What a run ID covers.** EXP-6 hashes a run's resolved inputs, apart
   from its execution settings. Methods tables need the names of the catalog
   entries a run came from and the sources of its material's values
   (PAPER-5). If those are part of the hashed inputs, renaming a catalog
   entry or correcting a reference changes the ID of every run that uses it,
   and two studies that define the same run can't share it.
2. **Where the format version is written.** The contract puts it only in
   `provenance.json`. But YADE reads `inputs.json` before any provenance
   exists, and a failed run has `failure.json` and never gets provenance.
3. **When version 1 is final.** Parts of the format come with later M1
   units: the packing method's settings with the packing code, the series
   columns' final list with the protocol code. No data store holds any run
   or packing yet.

## Decision

1. A run's `inputs.json` has three parts. The **identity** holds everything
   that can change the outputs (ARCH-3): the material's values, the
   protocol, the numerical settings, the packing by its ID, the environment
   ID and the simulation code's fingerprint. Only the identity is hashed into
   the run ID (EXP-6). The **execution** settings are recorded but not
   hashed, as EXP-6 already says. The **description** is recorded but not
   hashed: the catalog names of the specimen, packing, material and
   protocol, and where the material's values come from. A packing's
   `inputs.json` has the same shape. Optional fields left unset are left
   out of the hashed JSON, so adding an optional field later changes no
   existing ID.
2. Every JSON file of a run or packing directory names the directory's
   format version: `"format": "run-directory/1"`. Packing directories share
   the version, as the contract already says.
3. Version 1 stays a draft until the first real run is written to a data
   store. Until then it may change without a new version; from then on,
   ARCH-11's rules apply.

## Alternatives considered

- **Hash the names and sources too:** follows EXP-6's wording as it stood,
  but fixing a typo in a reference would redo every run of that material.
  Studies couldn't share runs that differ only in a catalog name.
- **Leave names and sources out of the run directory:** methods tables
  would read them from the catalog at build time. But a catalog entry can
  change after its runs, and the table would then describe values the runs
  didn't use.
- **One version per file** (`run-inputs/1`, `run-provenance/1` and so on):
  more versions to read forever, for no gain. The files of a directory
  change together.
- **Freeze version 1 now:** every change still to come in M1 would need a
  version 2 before any data exists, and a reader for a version 1 that no
  data uses.

## Consequences

- A run directory says what it ran and where the values came from, and two
  studies that define the same run share it.
- A run directory holds no study, variation or replicate number, since
  several studies can share a run. Each study's results list its runs
  (DATA-7).
- Anyone can recompute a run's ID from its `inputs.json` alone, and readers
  refuse a file whose ID doesn't match its identity.
