# SPDX-License-Identifier: MIT
"""CPM, YADE's concrete particle model: its material, contacts and bonds (ARCH-4).

Every value of the material comes from its `CpmValues`; every other CPM
setting keeps YADE's default, which the environment ID fixes (ARCH-3).
Spheres touch boundaries, such as platens, made of YADE's `FrictMat`
(decision 0011).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from yade.wrapper import (
    CpmMat,
    CpmPhys,
    Ip2_CpmMat_CpmMat_CpmPhys,
    Ip2_FrictMat_CpmMat_FrictPhys,
    Law2_ScGeom_CpmPhys_Cpm,
    Law2_ScGeom_FrictPhys_CundallStrack,
)

if TYPE_CHECKING:
    import numpy.typing as npt
    from yade.wrapper import Bo1_Sphere_Aabb, Ig2_Sphere_Sphere_ScGeom, Omega

    from forge_yade.schemas.catalog import CpmValues
    from forge_yade.sim.files import Floats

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


def physics() -> list[Ip2_CpmMat_CpmMat_CpmPhys | Ip2_FrictMat_CpmMat_FrictPhys]:
    """Return the functors that make the contacts' physics.

    Between spheres, CPM's own (`CpmPhys`). Between a sphere and a boundary,
    frictional (`FrictPhys`): the normal stiffness is the harmonic mean of
    the two Young's moduli times the radius, so at most twice the
    material's, and the friction angle is the smaller of the two.
    """
    return [Ip2_CpmMat_CpmMat_CpmPhys(), Ip2_FrictMat_CpmMat_FrictPhys()]


def laws() -> list[Law2_ScGeom_CpmPhys_Cpm | Law2_ScGeom_FrictPhys_CundallStrack]:
    """Return the contact laws: CPM's between spheres, Coulomb's with boundaries."""
    return [Law2_ScGeom_CpmPhys_Cpm(), Law2_ScGeom_FrictPhys_CundallStrack()]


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


def bonds(omega: Omega) -> tuple[npt.NDArray[np.int64], Floats]:
    """Return each bond's two bodies, (m, 2), and its damage, (m,), in order.

    The damage is CPM's own variable, `omega`: from 0 to 1, where a bond holds
    no more tension. CPM never removes a bond, however damaged. Contacts made
    since the specimen was built aren't bonds.
    """
    found = sorted(
        (*sorted((contact.id1, contact.id2)), contact.phys.omega)
        for contact in omega.interactions
        if contact.isReal
        and isinstance(contact.phys, CpmPhys)
        and contact.phys.isCohesive
    )
    pairs = np.array([bond[:2] for bond in found], dtype=np.int64).reshape(-1, 2)
    return pairs, np.array([bond[2] for bond in found], dtype=np.float64)
