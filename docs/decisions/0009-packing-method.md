# 0009. The packing method: spheres grown in the box

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-19
- **Changes:** the packing recipe's schema, which gains its method; the
  run-directory contract, `docs/interfaces/run-directory.md`, which names
  `packing.npz`'s arrays (ROAD-3). Version 1 of the run directory is still
  a draft (decision 0008), so neither needs a new version.

## Context

A packing recipe names its generation method (§2.1), and calibrated values
hold only for the packing settings they were calibrated with: the size
distribution, the method and the packing density (CAL-6). M1's protocol
compresses a box between platens. So the method must fill the recipe's box,
leave its faces flat enough for the platens to touch many spheres, and
repeat bit for bit with the same seed (R2).

A spike compared three methods on the example recipe (a 50 mm cube, mean
radius 2.5 mm, spread 0.3) with YADE 2026.1.0 in the pinned arm64
environment image, on one thread. The solid fraction is the spheres' volume
over the box's; the core is the cube 3 radii in from each face, the shell
the rest. Each run used seed 1, then seed 1 again in a new container, then
seed 2:

| | `randomDensePack`, periodic cell | `randomDensePack`, between walls | Growth to 0.60 |
|---|---|---|---|
| Spheres | 714 | 246 | 1051 |
| Solid fraction: box, core, shell | 0.39, 0.55, 0.30 | 0.39, 0.61, 0.28 | 0.600, 0.64, 0.58 |
| Spheres touching the face with fewest | 0 | 0 | 81 |
| Largest overlap, over the smaller radius | 1.4% | 0.1% | 2.4% |
| Time | 1.7 s | 6.3 s | 13 to 19 s |
| Seed 1 twice gave the same bytes | yes | yes | yes |

- `randomDensePack` builds a packing larger than the box, then keeps the
  spheres that lie wholly inside it. The faces come out rough, and the shell
  loose. Its periodic branch compacts with a friction angle of 0.5 rad,
  fixed in YADE's code, so its density can't be chosen. Between walls, the
  compacted packing came out smaller than the box, and filled only part of
  it.
- Growth fills the box by construction, and its density is the recipe's.
  Near 0.64, the spheres jam: overlaps reached 12% of the smaller radius.
  At 0.55, they stopped touching, and a stopping rule based on the
  unbalanced force alone never ended the relaxation. Given the number of
  spheres, `makeCloud` spreads the radii evenly over `radius * (1 ±
  relative_spread)` instead of drawing them, so replicates differ only in
  the spheres' positions.

## Decision

1. Packings are made by **growth**: `makeCloud` places the spheres in the
   box at a fraction of their final radii, at positions drawn from the
   packing's seed. Their number is the one that gives the recipe's solid
   fraction. The radii then grow in equal ratios to their final size,
   inside walls on the box's faces, with relaxation after each step; then
   the packing relaxes until the forces balance.
2. The recipe's `method` table holds every setting of the method, each
   required (ARCH-3): the solid fraction, the starting scale of the radii,
   the growth and relaxation steps, the unbalanced force that ends the
   relaxation, a step limit (EXP-11), the numerical settings, and the
   contacts' settings during compaction. Those belong to the packing, not to
   a material (§2.1).
3. `packing.npz` holds two arrays: `centers`, the spheres' centres as
   float64 in metres, shape `(n, 3)`, with the box's lower corner at the
   origin; and `radii`, float64 in metres, shape `(n,)`, in the same order.

## Alternatives considered

- **`randomDensePack` in a periodic cell:** ten times faster, but rough
  faces, a loose shell and a density that can't be set.
- **`randomDensePack` between walls:** didn't fill the box. Enlarging it
  (`cropLayers`) still leaves the faces rough.
- **Compressing walls to a target stress** (YADE's triaxial compaction):
  the box would end at whatever size the stress gives, not the recipe's.
  Not tried.
- **Our own periodic compaction without friction, then cropping:** would
  set the density, but keeps the rough faces. Not tried.

## Consequences

- A recipe states its density, which calibration records (CAL-6).
- A packing takes seconds to minutes, and grows with the number of spheres.
  EXP-8 generates each one once, and shares it.
- The solid fraction has a ceiling near jamming, about 0.62 for this size
  distribution. Above it the overlaps grow, and the packing is stressed.
- Still to settle with the packing code, while version 1 is a draft: a
  stopping rule that also ends when the spheres don't touch, and how a
  packing fails when `makeCloud` can't place every sphere.
