# SPDX-License-Identifier: MIT
"""Specimens: a stored packing's spheres, of one material, bonded (§2.1).

`build` sets up YADE's scene from the packing a run's inputs name (ARCH-2):
the spheres, their material, the engines and the time step. A built
specimen is at rest: its bonds start without force. Tests add their
boundaries to it: boxes, of YADE's `FrictMat`, which the engines already
handle (decision 0011). `snapshot` reads the specimen back from the scene, at
any step (decision 0033).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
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
from forge_yade.sim.scene import spheres
from forge_yade.sim.snapshots import Snapshot

if TYPE_CHECKING:
    from forge_yade.schemas.catalog import CpmValues
    from forge_yade.schemas.study import Numerics


def build(packing: bytes, material: CpmValues, numerics: Numerics) -> Omega:
    """Build the specimen from `packing.npz`'s bytes, and return YADE's scene.

    Every pair of spheres within the material's interaction radius is bonded
    (CONCEPT-3: one material). Raises `FailedError` if the bytes aren't a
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


def snapshot(omega: Omega) -> Snapshot:
    """Return the specimen as it is now, without its boundaries.

    A built specimen's spheres are its scene's first bodies, so their numbers
    in YADE are their rows in the packing. YADE computes each one's mean stress
    from its contact forces, those of the last step.
    """
    centers, radii = spheres(omega)
    tensors = np.array(
        [
            [[tensor[row, column] for column in range(3)] for row in range(3)]
            for tensor in utils.bodyStressTensors()[: len(radii)]
        ],
        dtype=np.float64,
    ).reshape(-1, 3, 3)
    symmetric = (tensors + tensors.transpose(0, 2, 1)) / 2
    x, y, z = range(3)
    # STRESS_COMPONENTS' order.
    stress = symmetric[:, (x, y, z, x, y, x), (x, y, z, y, z, z)]
    bonds, damage = cpm.bonds(omega)
    return Snapshot(
        step=omega.iter,
        time=omega.time,
        centers=centers,
        radii=radii,
        stress=stress,
        bonds=bonds,
        damage=damage,
    )
