# 0017. After the pilot: M1 loads at -0.1/s and keeps its material

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** nothing in the spec. It sets the tolerance that
  `studies/m1-pilot/study.toml` left to the project lead, and settles M1's
  strain rate and material values

## Context

M1's pilot checks the settings that M1's study keeps. It ran on the Mac
(arm64) at commit b8887b2: 18 runs, six variations of the 50 mm cube on the
same three packings. Its results are
`results/m1-pilot/763c6da2d0e44519c71e340502240255c0d84f47941b67c4ec0e5ac687a6896a/`
in the Mac's data store. An earlier attempt the same day lost five runs to
the stopping rule that decision 0016 corrects.

**The base,** at -0.1/s with a time step factor of 0.3 and damping of 0.4:

| Metric | Mean | Scatter (deviation over mean) | Target |
|---|---|---|---|
| Peak stress | 7.13 MPa | 2.0% | 3.94 MPa |
| Elastic modulus | 2.05 GPa | 4.2% | 2.0 GPa |
| Strain at peak | 4.98e-3 | 3.2% | none |

**Changes from the base,** on each of the three packings:

| Variation | Peak stress | Elastic modulus |
|---|---|---|
| -1/s | +1.5%, +2.0%, +1.4% | +0.4%, +0.8%, +0.1% |
| -0.3/s | +0.6%, +1.3%, +0.4% | +0.2%, +0.4%, 0.0% |
| -0.03/s | +0.2%, +0.2%, -0.2% | +0.1%, 0.0%, 0.0% |
| time step factor 0.15 | 0.0%, +0.2%, 0.0% | 0.0%, +0.1%, 0.0% |
| damping 0.2 | -0.5%, +0.3%, -2.5% | -0.1%, +0.1%, -0.2% |

- **Rate.** The study keeps the fastest rate whose results match the next
  slower one's within a tolerance. From -1/s to -0.3/s the peak stress
  changes by up to 0.9%, from -0.3/s to -0.1/s by up to 1.3%, and from
  -0.1/s to -0.03/s by up to 0.2%.
- **Strength.** The material overshoots its target 1.8 times. That was
  expected: in the pinned YADE, CPM's contacts never damage in compression
  (`catalog/materials/aac-500-cpm.toml`). The target was measured on 100 mm
  cubes, and the pilot's are 50 mm.

The lead chose both points below in conversation on 2026-12-22.

## Decision

1. **The rate tolerance is 0.5%,** for each key metric on each packing. The
   fastest rate that meets it is **-0.1/s**, which the protocol already has.
2. **M1 keeps the material's values as they are,** overshoot included. M1
   shows that a study runs through to a paper with literature values, marked
   uncalibrated (§12.1). Fitting CPM to a published curve is M2's work
   (§12.2).

The time step factor and the damping stay at the base's 0.3 and 0.4.

## Alternatives considered

- **A tolerance of 1% or 2%:** would keep -1/s, since each rate is compared
  only with the next slower one. The small changes add up: at -1/s the peak
  stress is up to 2.0% above the base's, as much as the default margin of a
  comparison (REPRO-6). It would save about two minutes a run.
- **Loading at -0.03/s:** changes the key metrics by 0.2% at most, for about
  three times the computing time.
- **Capping compression with CPM's `epsSoft`:** the first remedy if the
  strength had to match now. It turns on a part of the contact law that's
  off by default, and nothing yet shows that it follows cellular concrete's
  curve. It belongs with M2's fit.
- **Lowering `eps_crack_onset`:** would also lower the tensile strength,
  which the present value was derived from.

## Consequences

- M1's figure and value will show a strength about 1.8 times that of the
  concrete its values describe. The paper has to say so, and that the
  material isn't calibrated.
- **For RISK-1:** besides being too strong, the specimen is brittle. At
  -0.1/s the stress halves within a further strain of 5e-4 to 9e-4 after the
  peak, where cellular concrete is expected to crush progressively.
- **The curve after the peak isn't settled as the peak is.** That strain
  goes from 4e-4 to 7e-4 at -0.03/s, to 1.2e-3 to 1.5e-3 at -1/s, and with
  damping of 0.2 it's 3e-4 to 4e-4. A metric taken there, or M2's fit beyond
  the peak, needs its own check of rate and damping.
- **Damping has no consistent effect on the peak stress:** -0.9% on average,
  but one packing's fell by 2.5%, beyond the default margin.
- **The seating ends just before the modulus fit begins.** Between 10% and
  15% of the peak the curve is still 14% to 18% less steep than in the fit's
  band, which starts at 15%.
- **The comparison with amd64 needs many more runs than three.** By
  REPRO-6's example, a scatter of 4.2% and a margin of 2% ask for about 80
  runs in each set, about three core-hours each. Three replicates measure the
  scatter only roughly, so `forge plan`'s warning should decide.
- **Cost:** 0.9 core-hours for the 18 runs, against the study's estimate of
  3. A base run takes about 2.4 minutes with six at a time, and writes about
  0.1 MB.
