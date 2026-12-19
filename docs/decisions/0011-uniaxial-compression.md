# 0011. Uniaxial compression: platens, measures and stopping

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-19
- **Changes:** the protocol's schema, which gains its platens; the meaning
  of `series.csv`'s two measures, in the run-directory schemas. Version 1 of
  the run directory is still a draft (decision 0008), so neither needs a new
  version (ROAD-3)

## Context

M1's protocol compresses a box between platens (decision 0009), and its
schema already holds the strain rate, the two ways the test stops, a step
limit and how often measurements are recorded. It doesn't say how the
platens touch the spheres, how they move, how strain and stress are
measured, or when "after the peak" begins. These choices shape every
result, so they belong in a record before the code.

Probes and a spike in the pinned arm64 environment image, on one thread,
with the example packing and the example run's made-up CPM values
(Young's modulus 1.2 GPa, tensile strength 0.3 MPa):

- YADE pairs a frictional platen with a CPM sphere through
  `Ip2_FrictMat_CpmMat_FrictPhys`. The contact's normal stiffness is the
  harmonic mean of the two Young's moduli times the radius, and its
  friction angle is the smaller of the two.
- **Two ways of loading** the 50 mm example (1051 spheres), at a strain
  rate of -1/s:

  | | Frictional platens | Moving end layers of spheres |
  |---|---|---|
  | What moves | two rigid plates, touching the outermost spheres | the spheres within one mean radius of each end (about 100 each), held at a set velocity |
  | Curve | stiffens through a seating stage up to a strain of about 2e-3, rises linearly at about 1.1 GPa, peaks at 4.6 MPa at a strain of 5.8e-3, then softens | stiff from the start, about 6 MPa by a strain of 4e-3, then wanders between 5.8 and 7.1 MPa up to a strain of 1.2e-2 before softening |
  | Time to half the peak after it | 13 s, 10,100 steps | 21 s, 16,400 steps |

- The spheres reach past the recipe's box by up to 0.05 mm (2% of a
  radius) in the 50 mm example, and by up to 0.4 mm in a 20 mm one. In the
  20 mm box, each platen still touched a single sphere at a strain of
  2.5e-3. The specimen's real extent is not the recipe's box.
- After loading part way and stopping the platens, the stress the platens
  measure and the stress computed from the contacts (YADE's
  `bodyStressTensors`, over the spheres' volumes) differed by 0.05% to
  0.06% in a 30 mm example. The gap didn't shrink as the specimen settled
  further: the unbalanced force went from 2e-3 to 7e-6.

## Decision

1. **Platens.** Two rigid boxes perpendicular to z, made of YADE's
   `FrictMat`. Their settings are a new required table of the protocol,
   `platens`: Young's modulus, the ratio of shear to normal stiffness
   (`poisson`), and the friction angle (ARCH-3). Their contacts with the
   spheres use YADE's frictional law, with the stiffness and friction that
   YADE combines from the platens' settings and the material's (above).
   The contact model's module supplies that pairing, so protocols import no
   contact model (ARCH-4). Each platen spans three times the specimen's
   width and depth, centred on it, so no sphere leaves it; that's not a
   setting, since it changes nothing while every sphere stays on the platen.
2. **Placement.** The platens' inner faces start at the lowest point of
   the lowest sphere and at the highest point of the highest one, so they
   start without force. The initial height `H0` is their gap. The initial
   cross-section `A0` is the specimen's width times its depth, both
   measured from the spheres in the same way, not taken from the recipe.
3. **Loading.** Both platens move toward each other, each at
   `|strain_rate| × H0 / 2`, from the first step after the specimen is
   built. The sides are free, and there's no gravity.
4. **Measures,** in `series.csv`:
   - `axial_strain = (H - H0) / H0`, where `H` is the platens' gap;
   - `axial_stress = (F_bottom - F_top) / (2 × A0)`, where `F_bottom` and
     `F_top` are the z components of the forces the spheres exert on each
     platen.

   Both are negative in compression and nominal, as labs report them. The
   strain includes the seating at the start; metrics such as the modulus
   are measured on the rising branch, not from the origin (the analysis
   unit).
5. **Stopping,** checked each time a row is recorded:
   - the strain reaches `stop_strain`: the run is complete;
   - the stress has fallen strictly below `stop_after_peak` times the
     largest stress so far: complete. "Strictly" keeps the start, when no
     force has built up, from ending the test;
   - `max_steps` comes first: the run fails, "step-limit" (EXP-11);
   - the stress or a position becomes NaN or infinite: it fails,
     "non-finite".
6. **QUAL-2's check of this protocol:** load part way up the rising
   branch, stop the platens, and relax until the unbalanced force is at
   most 1e-3. The stress from the contacts, over `A0 × H`, must then match
   the platens' stress within 0.5%. The probe's gap was 0.06%; a wrong
   cross-section, the recipe's box instead of the spheres' extent, would
   have been 2.6% off.

## Alternatives considered

- **Moving end layers of spheres,** as YADE's own CPM examples do: needs no
  platen settings and has no seating stage, but holding the ends rigid
  confines them. The curve stayed on a plateau for twice the strain to the
  platens' peak before softening, the run took 60% longer, and the layer's
  thickness would be one more setting.
- **Platens at the recipe's box faces:** where the packing's walls were.
  The spheres reaching past them would start with large forces, and so with
  stress in the specimen before any loading.
- **Frictionless platens:** one setting fewer, but labs' platens have
  friction, and it changes the measured strength. A friction angle of 0
  gives them.
- **True stress, over the current cross-section:** needs the sides'
  position, which free sides don't give simply, and labs report nominal
  stress.

## Consequences

- A protocol entry states its platens. The example protocol, and the
  example runs, change with it; their run IDs are recomputed.
- The seating stage depends on how flat the packing's faces are. Small
  boxes, a few sphere diameters wide, have rough faces; tests use boxes
  large enough for the platens to touch many spheres.
- The 0.5% tolerance is the lead's, set by this record. Changing it needs a
  new record.
