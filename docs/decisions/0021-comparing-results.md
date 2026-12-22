# 0021. Comparing results: replicates count, not runs

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** REPRO-6 and what the spec concludes from it: §3.7's first open
  question, §6.2's example and RISK-8 (ROAD-3). The host contract,
  `docs/interfaces/host.md`: `forge compare` sees one more folder, read-only

## Context

REPRO-6 averages a metric's relative difference over a study's variations, and
asks that the average's 90% confidence interval lie within the margin. It
said that at 3% scatter, a 2% margin needs about 40 runs in each set, "counted
over all variations". So §6.2 took 3 variations of 14 replicates to be enough.

That holds only if variations scatter independently. They don't have to:
replicate *k* uses the same seeds in every variation (REPRO-3), so unless the
study varies the packing itself, it starts from the same one. M1's pilot shows the effect, with three replicates of
six variations:

| Metric | Scatter within a variation | Of replicates averaged over the six | Expected if independent |
|---|---|---|---|
| peak stress | 1.62% | 1.61% | 0.66% |
| elastic modulus | 4.04% | 4.04% | 1.65% |

Averaging over the variations gained nothing. Counting their runs as separate
evidence would make the interval too narrow, and declare agreement more often
than the 5% that REPRO-6 allows. The pilot's variations are numerical settings
of one material, and three replicates say little about the size of a scatter.
Other sweeps may share less of it.

The same seeds could also have paired each replicate with the other set's,
which takes far fewer runs if the two follow each other. A trial on GitHub's
runners, on 2026-12-22, ran M1's study there with its ten replicates:

- **On arm64, every packing and run repeated the Mac's bit for bit,** in the
  same environment image.
- **On amd64, replicate *k* had nothing to do with the Mac's.** Their
  correlation was +0.02 for the peak stress and -0.29 for the modulus.

`forge compare` also has to read results from outside the data store, which
its container can't see (ENV-9).

## Decision

1. **The replicate is the unit of evidence.** Each replicate's values, relative
   to the original's mean in their variation, are averaged over the variations
   first. The interval comes from the scatter of those averages. If variations
   do scatter independently, the averages scatter less, and fewer replicates
   are enough, without assuming it.
2. **The number needed is a number of replicates in each set:** about 40 at 3%
   scatter and a 2% margin, however many variations there are. `forge plan`
   warns by that count.
3. **Welch's t-interval** compares the two sets, since they may scatter
   differently. Replicates aren't paired between the sets. Student's t is
   computed in `analysis/`: the image has no SciPy.
4. **When a metric fails,** the difference is too large if it's beyond the
   margin itself. Otherwise there are too few runs, and the message says about
   how many replicates it takes.
5. **`forge compare` compares complete runs in the data store with a results
   folder,** `results/<study>/<results-id>/`, from any data store. It writes
   nothing. It refuses results of another study, with other variations, or
   that share a run with this one, since a run can't confirm itself.
6. **The forge script mounts that folder read-only** at `/forge/against`, for
   this command only.

## Alternatives considered

- **Keep counting runs:** cheaper, but wrong whenever variations share their
  packings, which REPRO-3 makes the rule.
- **Pair replicates by seed between the sets:** the trial shows no gain across
  architectures. At its scatter, pairs would take as many replicates.
- **Give each variation its own seeds:** its runs would count separately, but
  comparisons between variations, which studies are for, would lose the
  sharpness REPRO-3 gives them.
- **Add SciPy to the image:** its t-distribution is better tested, but it takes
  a new environment, and running M1's study again in it. Ours is checked
  against published tables.
- **Copy the other results into the data store first:** needs no mount, but
  mixes another machine's results with this one's, by hand.

## Consequences

- §6.2's density sweep, at 42 runs, is too small for the default margin at 3%
  scatter: it would take about 120. Its size, which M2's first criterion
  quotes, is settled when M2 is planned.
- This code is in `analysis/`, so results get new IDs when it merges, and the
  demo paper's exhibits go stale. They're rebuilt once, at the end of M1's
  comparison with amd64. No run goes stale.
- Results made for a comparison have to be brought to the machine that compares
  them, as a folder. `forge pull` will do it from M3 on.
