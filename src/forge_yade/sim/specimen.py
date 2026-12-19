# SPDX-License-Identifier: MIT
"""Specimens: a stored packing's spheres, of one material, bonded (§2.1).

`build` sets up YADE's scene from the packing a run's inputs name (ARCH-2):
the spheres, their material, the engines and the time step. A built
specimen is at rest: its bonds start without force. Test protocols add
their boundaries to it: boxes, of YADE's `FrictMat`, which the engines
already handle (decision 0011).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from yade import utils
from yade.wrapper import (
    Bo1_Box_Aabb,
    Bo1_Sphere_Aabb,
    ForceResetter,
    Ig2_Box_Sphere_ScGeom,
    Ig2_Sphere_Sphere_ScGeom,
    InsertionSortCollider,
    InteractionLoop,
    NewtonIntegrator,
    Omega,
)

from forge_yade.sim.contact_models import cpm
from forge_yade.sim.files import read_packing

if TYPE_CHECKING:
    from pathlib import Path

    from forge_yade.schemas.catalog import CpmValues
    from forge_yade.schemas.study import Numerics


def build(packing: Path, material: CpmValues, numerics: Numerics) -> Omega:
    """Build the specimen from `packing.npz`, and return YADE's scene.

    Every pair of spheres within the material's interaction radius is bonded
    (CONCEPT-3: one material). Raises `FailedError` if the file isn't a
    packing's arrays.
    """
    centers, radii = read_packing(packing)
    omega = Omega()
    omega.reset()
    material_id = omega.materials.append(cpm.material(material))
    omega.bodies.append(
        [
            utils.sphere(tuple(center), float(radius), material=material_id)
            for center, radius in zip(centers, radii, strict=True)
        ]
    )
    bounds = Bo1_Sphere_Aabb()
    geometry = Ig2_Sphere_Sphere_ScGeom()
    omega.engines = [
        ForceResetter(),
        InsertionSortCollider([bounds, Bo1_Box_Aabb()]),
        InteractionLoop([geometry, Ig2_Box_Sphere_ScGeom()], cpm.physics(), cpm.laws()),
        NewtonIntegrator(damping=numerics.damping),
    ]
    omega.dt = numerics.time_step_factor * utils.PWaveTimeStep()
    cpm.bond(omega, material, bounds, geometry)
    return omega
