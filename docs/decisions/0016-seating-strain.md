# 0016. The after-peak stop waits until the specimen is seated

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** decision 0011's stopping rule (its point 5), and the
  protocol's schema, which gains an optional setting, `seating_strain`. The
  protocol is part of a run's inputs, so this amends the run-directory
  contract, `docs/interfaces/run-directory.md`. It stays at version 1, which
  is no longer a draft (ROAD-3, ARCH-11)

## Context

Decision 0011 ends a compression test once the stress falls strictly below
`stop_after_peak` times the largest stress so far, from the first row on.
M1's pilot, on 2026-12-22, showed that the rule can fire before the test
has begun. Five of its 18 runs stopped by step 2,201, at stresses under
2 kPa, where the others peaked at 7.1 to 7.4 MPa. All five start from the
same packing, replicate 2's:

| Replicate 2's run | Largest stress | At strain | Ended |
|---|---|---|---|
| -0.03/s | 187 Pa | 6.0e-6 | too early |
| -0.1/s (the base) | 623 Pa | 2.0e-5 | too early |
| -0.1/s, time step halved | 623 Pa | 2.0e-5 | too early |
| -0.1/s, damping 0.2 | 536 Pa | 1.7e-5 | too early |
| -0.3/s | 1,868 Pa | 6.0e-5 | too early |
| -1/s | 7.13 MPa | 5.3e-3 | after its real peak |

- **The specimen rocks before it's seated.** In this packing one sphere
  stands out at each end: the platens would reach a second one only at a
  strain of about 2.3e-4. In the other two packings, one of the platens
  reaches a second sphere by 5e-6. The two spheres sit on opposite sides of
  the axis, about 35 mm apart, so the platens push off-centre and turn the
  specimen, which then swings away from them. The stress rises, then
  falls below half its largest value, and the rule takes that for the
  specimen's peak. Replaying the base run showed it: at the bump's peak, the
  specimen turning as one body holds 99% of the kinetic energy, and the two
  spheres 0.2%.
- **A regular lattice does the same.** With a sphere standing out at
  opposite edges of its ends, the stress falls to zero before the platens
  reach the others. With the two spheres facing each other, it never falls.
- **It isn't a numerical artefact.** At the three slower rates the bump
  peaks at the same time, 2.0e-4 s, with a stress proportional to the rate,
  and halving the time step doesn't change it. At -1/s the platens gained
  other spheres before the stress could halve.
- **Nothing reports it.** The runs are recorded as complete.
  `forge results` couldn't compute their modulus, so it refused the study,
  but only because a single row fell in the modulus band. With rows recorded
  more often, it would have reported a strength of 623 Pa.
- **It isn't only that packing.** At -0.03/s, replicate 3's stress also fell
  while seating, to 87% of its largest value, then rose again. A
  `stop_after_peak` above 0.87 would have ended that run too.
- **Once seated, the rule works.** In the 13 runs that went on to a real
  peak, the stress never fell below 95% of its largest value between a
  strain of 1e-4 and that peak.

The pilot's runs are also the first real runs written to a data store. So
`run-directory/1` and `data-store/1` are no longer drafts (decisions 0008
and 0010), and ARCH-11's rules now apply to both.

## Decision

1. **The after-peak stop waits for a strain.** The protocol gains
   `seating_strain`, a negative strain. A row can end the test through
   `stop_after_peak` only if its strain has reached `seating_strain`. The
   largest stress so far still counts every row, from the first. The other
   ways a test ends are unchanged.
2. **It must come before `stop_strain`:** the schema refuses a
   `seating_strain` that isn't between `stop_strain` and 0, both excluded.
3. **It's optional in the schema and required in configs.** Runs already in
   a store don't have it. Unset, it means what version 1 meant until now:
   the rule applies from the first row. Those files stay readable, and their
   IDs don't change (decision 0008). A reader from before this change
   refuses the new key rather than misreading it, so the version stays 1
   (ARCH-11). `forge check` refuses a study whose protocol doesn't set it,
   so no new run can meet the old rule by omission (ARCH-3).
4. **For `catalog/protocols/uniaxial-compression.toml`, it's -2e-3.** That's
   where decision 0011's spike saw the seating stage end. It's three times
   the strain at which replicate 2's platens would each have reached six
   spheres (6.6e-4), and less than half the strain at the pilot's peaks
   (4.8e-3 to 5.3e-3). By then the stress was 1.8 to 2.9 MPa in the pilot,
   over 900 times the largest bump.

Setting it too far out loses little: if a specimen breaks before
`seating_strain`, its peak is already recorded, and the test ends at the
first row past it. Setting it too close brings the fault back.

## Alternatives considered

- **No after-peak stop:** every test runs to `stop_strain`. It needs no
  code, only a tiny `stop_after_peak`, but at -0.02 it takes about 3.6 times
  the steps. This is the fallback if `seating_strain` proves unreliable.
- **A smallest stress instead of a strain:** it would have to sit above the
  bump, which grows with the strain rate, and below the strength of every
  material the protocol loads. A strain is the same kind of setting as
  `stop_strain`.
- **A lower `stop_after_peak`:** the stress was still falling when the runs
  stopped, and it can fall to zero, as in the lattice, so a lower fraction
  would only delay the fault. It also lengthens every test.
- **Several rows in a row below the fraction:** the number needed depends on
  the time step and on `record_every`, so changing either could bring the
  fault back.
- **A constant in the code:** it can change a result, so ARCH-3 wants it in
  the run's inputs.
- **A required setting, with `run-directory/2`:** forge would need two
  schemas for the protocol, to keep reading version 1, for the same meaning.
- **Flattening the specimen's ends, or preloading it,** as labs do: this
  treats the cause, and would shorten the seating stage. But it changes the
  initial height, the strains and so every result. It's worth its own
  record if the seating turns out to disturb a metric.

## Consequences

- The protocol's code and schema change, so the pilot's 18 runs get new IDs
  and run again. `forge plan` lists them as new, not stale, since their
  inputs change too. The three packings are also made again, because their
  fingerprint covers the schema's module (decision 0014). At the pilot's
  speeds this takes minutes.
- The runs already in the store stay as they are (DATA-3, DATA-4). The five
  that ended too early still read as complete, but no study plans them any
  more, so no results use them.
- `run-directory.md`, `data-store.md` and their schemas stop calling
  version 1 a draft, and `run-directory.md` names this record.
- Both `uniaxial-compression.toml` files, the catalog's and the tests'
  example, gain the setting in the same commit (ARCH-11). The example run
  directory stays without it, as a version 1 file that must keep reading.
- Tests to add: a simulation test of the lattice that rocks, which the old
  rule ends too early (QUAL-2); one of the rule where the stress has already
  fallen when the strain reaches `seating_strain`; and unit tests of the
  setting's bounds, of `forge check`'s refusal, and of reading files that
  lack it. The lattice is the same on both architectures; a grown packing
  isn't, and may not rock on both.
- A specimen rougher than the pilot's needs a larger `seating_strain`.
  Decision 0011 saw platens still on a single sphere at 2.5e-3 in a 20 mm
  cube, so small specimens can't reuse -2e-3 unchecked.
