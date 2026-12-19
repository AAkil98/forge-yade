# SPDX-License-Identifier: MIT
"""CPM, YADE's concrete particle model: its material, and how it bonds (ARCH-4).

Every value of the material comes from its `CpmValues`; every other CPM
setting keeps YADE's default, which the environment ID fixes (ARCH-3).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from yade.wrapper import CpmMat, Ip2_CpmMat_CpmMat_CpmPhys, Law2_ScGeom_CpmPhys_Cpm

if TYPE_CHECKING:
    from yade.wrapper import Bo1_Sphere_Aabb, Ig2_Sphere_Sphere_ScGeom, Omega

    from forge_yade.schemas.catalog import CpmValues

YADE_NAMES = {
    "young": "young",
    "poisson": "poisson",
    "friction_angle": "frictionAngle",
    "sigma_t": "sigmaT",
    "eps_crack_onset": "epsCrackOnset",
    "rel_ductility": "relDuctility",
    "density": "density",
}
"""Each value of `CpmValues` that `CpmMat` holds, with its name in YADE.

`interaction_radius` isn't a `CpmMat` value: it sets how far bonds reach
when the specimen is built (`bond`)."""


def material(values: CpmValues) -> CpmMat:
    """Return YADE's `CpmMat` with the material's values."""
    return CpmMat(**{yade: getattr(values, ours) for ours, yade in YADE_NAMES.items()})


def physics() -> Ip2_CpmMat_CpmMat_CpmPhys:
    """Return the functor that makes CPM's contact physics (`CpmPhys`)."""
    return Ip2_CpmMat_CpmMat_CpmPhys()


def law() -> Law2_ScGeom_CpmPhys_Cpm:
    """Return CPM's contact law."""
    return Law2_ScGeom_CpmPhys_Cpm()


def bond(
    omega: Omega,
    values: CpmValues,
    bounds: Bo1_Sphere_Aabb,
    geometry: Ig2_Sphere_Sphere_ScGeom,
) -> None:
    """Bond every pair of particles within the interaction radius, in one step.

    `bounds` and `geometry` are the specimen's. Both reach
    `interaction_radius` times the sum of the radii for one step, then go
    back to their own reach. CPM records each bond's starting distance, so
    bonds start without force, overlaps included.
    """
    reach = (bounds.aabbEnlargeFactor, geometry.interactionDetectionFactor)
    bounds.aabbEnlargeFactor = values.interaction_radius
    geometry.interactionDetectionFactor = values.interaction_radius
    omega.step()
    bounds.aabbEnlargeFactor, geometry.interactionDetectionFactor = reach
