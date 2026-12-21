# 0013. Results: one folder per results ID, never changed

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-21
- **Changes:** the spec's data store layout (§7.2) and the data-store
  contract's (§1): `results/<study>/` holds one folder per results ID. A
  new schema, `src/forge_yade/schemas/results.py`, with example files in
  `tests/examples/results/1/` (ARCH-10). The store's version covers only
  its top level, and version 1 is still a draft (decision 0010), so it
  needs no new version (ROAD-3)

## Context

DATA-7 says what results are for: `forge results <study>` computes each
run's metrics and the statistics across replicates, and writes them to
`results/<study>/` with a provenance record like an exhibit's. Results can
be rebuilt from runs at any time, for example after a change to the
analysis code. REPRO-8 says exhibits cite results by ID and checksum, and
DATA-4 that forge deletes nothing on its own.

The spec doesn't say what a results ID is, whether rebuilding replaces
earlier results, which files results hold, or the sign of a metric. The
analysis code (M1's next unit) and exhibits need all four. The lead chose
results that never change, and positive compressive metrics, in
conversation on 2026-12-21.

## Decision

1. **Identity.** A study's results are identified by:
   - the study's name, and its protocol's loading type;
   - each variation, by name and in the study's order, with its complete
     runs by replicate;
   - the analysis code's fingerprint;
   - the environment ID.

   The results ID is the SHA-256 of that identity's canonical JSON
   (DATA-6), as a run's ID is. The analysis code's fingerprint is computed
   like the simulation code's, over `analysis/` and the results schema, so
   a change to how metrics are computed or written gives new results. The
   analysis unit writes it.
2. **One folder per ID, never changed.** Results live in
   `results/<study>/<results-id>/`. `forge results` writes them in a
   hidden folder beside it, then renames that folder into place in one
   step. `provenance.json`, written last, holds the other files'
   checksums. Readers treat a folder without it as not there, as they do
   run directories. If the folder already exists, there's nothing to do:
   the same runs, code and environment would give the same results (EXP-7).
3. **`metrics.csv`:** one row per complete run, by variation and then
   replicate. Its columns are `run_id`, `variation` and `replicate`, then
   the loading type's metrics, each defined once in code with its unit and
   meaning (DATA-5). Uniaxial compression's are `peak_stress` (Pa),
   `strain_at_peak` (1) and `elastic_modulus` (Pa).
   - **Compressive quantities are positive magnitudes,** as labs report
     them. `series.csv` keeps its signs, negative in compression
     (decision 0011).
   - How each metric is computed, such as the strain range a modulus is
     fitted over, is analysis code, which the fingerprint covers (§2.1).
4. **`statistics.csv`:** one row per variation, in the study's order. Its
   columns are `variation`, `runs` (how many complete runs it has), then
   `<metric>_mean` and `<metric>_std` for each metric, in the metric's
   unit. The standard deviation is the sample's (n − 1). A value that
   needs more runs than there are is left empty: the mean with no run, the
   standard deviation with fewer than two.
5. **`provenance.json`,** format `results/1`:
   - `results_id` and `identity`, as in 1;
   - `code`: the commit, and whether it had uncommitted changes (REPRO-9);
   - `read`: for each run, the files read, with their checksums;
   - `outputs`: the checksums of `metrics.csv` and `statistics.csv`.

   It records no time, so the same results give the same record, apart
   from the commit.
6. **No curves yet.** M1's exhibits read `series.csv` through forge's
   readers (PAPER-1). Averaged curves join results when an exhibit first
   needs them.
7. **Version.** `results/1` is a draft until a committed exhibit first
   cites results; until then it changes without a new version. Since the
   results schema counts in the analysis fingerprint, results written
   before a change get a new ID, rather than being misread. Readers refuse
   versions they don't know; results of an old version are rebuilt, not
   read (ARCH-11).

## Alternatives considered

- **Overwriting `results/<study>/` on each rebuild:** one folder per
  study, and simpler. But a rebuild would delete what a committed exhibit
  was built from (DATA-4), leaving its provenance pointing at results that
  no longer exist. And unchanged results would be recomputed every time.
- **Folders numbered in order:** no way to tell whether results match the
  current runs and code without reading them.
- **Statistics with one row per variation and metric:** one layout for any
  set of metrics, but the mean and standard deviation columns would change
  unit from row to row (DATA-5).
- **Negative compressive metrics, as in `series.csv`:** consistent with
  the series, but every exhibit, and every comparison with lab data, would
  flip the sign.
- **A timestamp in the record:** nothing reads it, and the same results
  would no longer give the same record.

## Consequences

- Rebuilding results never removes earlier ones. They accumulate, two
  small tables each, until DATA-4's delete command removes those no
  committed exhibit cites.
- `forge results` knows whether a study's results are current by computing
  their ID from the plan, without reading them.
- Exhibits cite results by ID, and an archive holds exactly those
  (PAPER-10).
- The analysis unit defines how each metric is computed, and the analysis
  fingerprint.
