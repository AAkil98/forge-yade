# SPDX-License-Identifier: MIT
"""Packings made by growing spheres inside the box (decision 0009).

`generate` reads a packing directory's `inputs.json` and writes
`packing.npz` next to it, and nothing else (ARCH-2). Every setting comes from
the recipe (ARCH-3), and every random choice from the packing's seed
(REPRO-3). On one thread, the same inputs give the same bytes (REPRO-10).
"""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

import numpy as np
from yade import pack, utils
from yade.wrapper import (
    Bo1_Box_Aabb,
    Bo1_Sphere_Aabb,
    ForceResetter,
    FrictMat,
    Ig2_Box_Sphere_ScGeom,
    Ig2_Sphere_Sphere_ScGeom,
    InsertionSortCollider,
    InteractionLoop,
    Ip2_FrictMat_FrictMat_FrictPhys,
    Law2_ScGeom_FrictPhys_CundallStrack,
    NewtonIntegrator,
    Omega,
    Sphere,
)

from forge_yade.schemas.run_directory import PackingInputs, read
from forge_yade.sim import FailedError

if TYPE_CHECKING:
    from pathlib import Path

    import numpy.typing as npt

    from forge_yade.schemas.catalog import PackingRecipe

INPUTS = "inputs.json"
OUTPUT = "packing.npz"


def generate(directory: Path) -> None:
    """Make the packing that `directory`'s `inputs.json` defines (EXP-8)."""
    inputs = read(directory / INPUTS, PackingInputs)
    centers, radii = grow(inputs.identity.recipe, inputs.identity.seed)
    with (directory / OUTPUT).open("wb") as file:
        np.savez(file, centers=centers, radii=radii)


def sphere_count(recipe: PackingRecipe) -> int:
    """Return how many spheres give the recipe's solid fraction, to the nearest.

    Radii spread uniformly over `radius * (1 ± spread)` have a mean cube of
    `radius³ (1 + spread²)`.
    """
    width, depth, height = recipe.shape.dimensions
    radius = recipe.particles.radius
    spread = recipe.particles.relative_spread
    sphere = 4 / 3 * math.pi * radius**3 * (1 + spread**2)
    return round(recipe.method.solid_fraction * width * depth * height / sphere)


def grow(
    recipe: PackingRecipe, seed: int
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Grow the recipe's packing, and return its centres and radii (decision 0009).

    The box's lower corner is at the origin. Raises `FailedError` if the
    spheres can't all be placed, the step limit comes first, or values become
    NaN or infinite (EXP-11).
    """
    method = recipe.method
    omega = Omega()
    omega.reset()
    contacts = method.contacts
    material = omega.materials.append(
        FrictMat(
            young=contacts.young,
            poisson=contacts.poisson,
            frictionAngle=contacts.friction_angle,
            density=contacts.density,
        )
    )
    corner = tuple(recipe.shape.dimensions)
    omega.bodies.append(
        utils.aabbWalls([(0, 0, 0), corner], thickness=0, material=material)
    )
    count = sphere_count(recipe)
    cloud = pack.SpherePack()
    placed = cloud.makeCloud(
        (0, 0, 0),
        corner,
        rMean=recipe.particles.radius * method.start_scale,
        rRelFuzz=recipe.particles.relative_spread,
        num=count,
        seed=seed,
    )
    if placed != count:
        message = (
            f"makeCloud placed {placed} of {count} spheres:"
            " lower start_scale or solid_fraction"
        )
        raise FailedError(reason="error", message=message, step=None)
    cloud.toSimulation(material=material)
    omega.engines = [
        ForceResetter(),
        InsertionSortCollider([Bo1_Sphere_Aabb(), Bo1_Box_Aabb()]),
        InteractionLoop(
            [Ig2_Sphere_Sphere_ScGeom(), Ig2_Box_Sphere_ScGeom()],
            [Ip2_FrictMat_FrictMat_FrictPhys()],
            [Law2_ScGeom_FrictPhys_CundallStrack()],
        ),
        NewtonIntegrator(damping=method.numerics.damping),
    ]
    ratio = (1 / method.start_scale) ** (1 / method.growth_steps)
    for _ in range(method.growth_steps):
        utils.growParticles(ratio)
        omega.dt = method.numerics.time_step_factor * utils.PWaveTimeStep()
        _run(omega, method.relax_steps)
    while not _settled(omega, method.max_unbalanced):
        if omega.iter + method.relax_steps > method.max_steps:
            message = (
                f"the unbalanced force is {utils.unbalancedForce():.3g},"
                f" above {method.max_unbalanced:.3g}, at the step limit"
            )
            raise FailedError(reason="step-limit", message=message, step=omega.iter)
        _run(omega, method.relax_steps)
    return _spheres(omega)


def _run(omega: Omega, steps: int) -> None:
    """Run `steps` steps, then stop if any sphere's position isn't finite."""
    omega.run(steps, wait=True)
    centers, _ = _spheres(omega)
    if not np.isfinite(centers).all():
        message = "a sphere's position became NaN or infinite"
        raise FailedError(reason="non-finite", message=message, step=omega.iter)


def _settled(omega: Omega, max_unbalanced: float) -> bool:
    """Whether the relaxation is over: the forces balance, or nothing touches.

    With no contacts there's no force to balance, and YADE's unbalanced force
    is NaN, so a rule based on it alone would never end (decision 0009).
    """
    if omega.interactions.countReal() == 0:
        return True
    return bool(utils.unbalancedForce() <= max_unbalanced)


def _spheres(
    omega: Omega,
) -> tuple[npt.NDArray[np.float64], npt.NDArray[np.float64]]:
    """Return the spheres' centres and radii, in the order they were made."""
    spheres = [body for body in omega.bodies if isinstance(body.shape, Sphere)]
    centers = np.array([tuple(b.state.pos) for b in spheres], dtype=np.float64)
    radii = np.array([b.shape.radius for b in spheres], dtype=np.float64)
    return centers.reshape(-1, 3), radii
