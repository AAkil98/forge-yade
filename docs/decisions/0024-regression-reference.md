# 0024. The first regression reference: M1's test, ten times faster

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-23
- **Changes:** QUAL-3 and §12.1, which named M1's own study as the first
  regression reference; QUAL-3's definition of reference values (ROAD-3)

## Context

Regression tests re-run a small study on every push, to catch a change to the
code that alters results by accident. QUAL-3 and §12.1 name M1's compression
study for it. With what M1 has measured since, that study can't fit in the full
tier:

- replicates scatter by 3.8% in peak stress and 8.5% in elastic modulus (300
  replicates on the Mac). For the modulus, REPRO-6's default margin of 2% then
  takes about 310 replicates in each set;
- a run takes about 330 s on one of GitHub's runners, and the full tier has
  about 9 of its 15 minutes left. That's room for about 7.

M1's pilot ran the same test at -1/s, ten times M1's loading rate. Its three
replicates took 16 to 17 s each on the Mac. Against the same three at -0.1/s,
the peak stress was 1.6% higher and the modulus 0.4% higher.

Same seeds don't always give the same results. On arm64, GitHub's runners
repeated the Mac's runs bit for bit; on amd64, replicate *k* had nothing to do
with the Mac's (decision 0021).

QUAL-3 also keeps only each metric's mean, standard error and number of
replicates as reference values. Since decision 0021, REPRO-6 compares
replicates, each averaged over the variations first, which those three numbers
don't allow once a study has more than one variation.

## Decision

1. **The first regression reference is a study of its own, `m1-regression`:**
   M1's specimen, material, protocol and numerics, loaded at -1/s.
2. **It has 16 replicates in one variation.** Its margins are 5% for the peak
   stress and 10% for the elastic modulus. The config gives this record as the
   reason they're wider than 2% (REPRO-6).
3. **Its reference values come from the Mac,** and CI compares with them on both
   architectures. Merging the pull request that adds them approves them. Any
   later change follows QUAL-3: a commit of its own, with a decision record.
4. **Reference values are each replicate's metrics,** in the folder that
   `forge results` writes, committed as it is. Its checksums show any edit, and
   its record names the runs, the commit and the environment.
5. **REPRO-10's check stays where it is,** on the launching tests' small study,
   which already runs twice in two data stores.

Its values are for catching changes only. No paper or exhibit cites them, since
M1's question is answered at -0.1/s (decision 0017).

## Alternatives considered

- **M1's study with 7 replicates:** it fits, but proves nothing. At that number,
  the modulus could only pass with a margin of about 15%.
- **M1's study, nightly or before each milestone:** keeps the narrow margins,
  but a change would be found long after it merged, and 312 replicates take a
  runner 7 to 14 hours.
- **A smaller cube:** faster too, but with fewer spheres the results probably
  scatter more, so it would need more replicates. Not tried.
- **The peak stress alone, at 2%:** about 60 replicates, too many even at -1/s,
  and nothing would watch the modulus.
- **Compare checksums with the Mac's:** on arm64 this catches any change at all,
  but it fails for harmless ones too, such as a new order of the spheres. On
  amd64 it can't work.

- **Move REPRO-10's check onto this study's runs:** it would show nothing more,
  and add a packing and a run to a tier short of time.

## Consequences

- **Time:** an estimated 5 to 11 minutes in CI, four at a time, depending on
  the runner. More than half of it is growing the packings, about 22 s each on
  the Mac. The slowest runners may go beyond the 15 minutes, so it's measured
  before the test merges. If it doesn't fit, this record is revisited.
- **What it can miss:** if the new results scatter independently of the
  reference, a change of about 4% in peak stress or 7.5% in modulus fails four
  times out of five. Smaller ones can pass.
- **False alarms:** when a change alters results without shifting their mean,
  the test still fails about one time in seven on each architecture, by chance.
  The same code gives the same answer each time, so running it again doesn't
  help. Someone has to look, and new reference values need a record.
- **These odds assume** that scatter at -1/s is the same as at -0.1/s. Three
  replicates can't tell: they gave 1.7% and 3.8%, and three understate it.
- **M2's second material** joins the regression tests (§12.2), and has to fit in
  what's left of the tier's time.
