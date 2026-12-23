# 0023. A new goal, G6: usable without knowing DEM

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-23
- **Changes:** §1.2, which gains G6; NG2; §1.4's table; §1.6 and §13.2, which
  gain two questions; the glossary, which gains *design brief*; §12's
  introduction and §12.6; RISK-6 (ROAD-3)

## Context

The project spec serves people who know DEM and can write config files. The
project lead wants more (2026-12-23): a platform where everything is prepared
for researchers and industry, who bring only their lab data or their
requirements. Cellular concrete is where it starts.

Compared with the spec as it stands:

| They bring | What they need back | Today |
|---|---|---|
| lab data on their material | a calibrated, validated model of it, and a report | planned for M4 (CAL-1 to CAL-10), but only through config files |
| what the material must achieve, for example 4 MPa at the lowest density | the density and pore structure predicted to do it, and how sure that is | missing: nothing works backwards from a need |

NG2 also rules out a graphical interface, which people who never write a
config file would need.

## Decision

1. **G6 becomes a goal,** with both ways in. What the second one brings is
   called a *design brief*, since "requirement" already means the spec's own.
2. **Lab data means ordinary tests.** Calibration for G6 may need only what an
   ordinary materials lab can measure, such as density, compressive strength
   and stiffness. This binds the choice of targets in the studies
   specifications from now on.
3. **The platform refuses rather than guesses.** It gives no answer to a design
   brief outside the range its material was validated for, and says which lab
   data is missing or unusable. A researcher can still run such a study under
   CAL-9, which marks its results as extrapolated. Someone who doesn't know DEM
   can't judge what that mark is worth.
4. **People still approve.** A person accepts each calibrated material, as CAL-4
   says.
5. **NG2 is narrowed.** A graphical interface may come, with a specification of
   its own. It may only write the config files and run the commands that
   anyone could use without it, so that every result keeps its provenance.
6. **Nothing is built for G6 before M4 passes** (ROAD-2). Its milestones are
   planned then, from the specifications of the graphical interface and of
   machine learning. Those may be written earlier.

## Alternatives considered

- **Leave the goals alone, and treat this as a later project:** keeps the scope
  small. But the choices made now, above all which lab tests calibration needs,
  could then shut these users out.
- **Lab data only, without design briefs:** much less to build, and most of it
  is planned. But a producer's question is often the second one.
- **Build the interface first,** to show the platform early: it would put a
  simple face on a material that isn't calibrated yet. M1's is 1.8 times too
  strong.
- **Answer every design brief, with a warning when it's extrapolated:** more
  helpful on the surface. The warning would be read by the people least able to
  weigh it.

## Consequences

- **Design briefs depend on the first paper.** It asks whether one calibrated
  solid predicts other densities. If it doesn't, the platform can't recommend
  one, and G6's second part has to be revised, by decision record.
- **Machine learning gets a clear purpose.** Answering a design brief means
  trying many designs, too many to simulate each one. A fast approximation
  proposes, and simulations confirm.
- M1 to M5 don't change. The studies specification for cellular concrete picks
  its targets with point 2 in mind.
- Two questions stay open, for before anything is built (§1.6): how others will
  use the platform, on their own machines or as a service, which decides how
  their confidential data is protected; and who accepts a material for a user
  who can't judge it.
- The project gets bigger, and RISK-6 with it.
