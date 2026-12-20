# SPDX-License-Identifier: MIT
"""Simulation tests of specimens built with CPM (src/forge_yade/sim/specimen.py).

One packing, grown once for the module from the example in a smaller box
(tests/simulation/examples.py), is built with the example run's material
values and numerical settings, which are made up.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest
from yade import utils
from yade.wrapper import Bo1_Sphere_Aabb, Ig2_Sphere_Sphere_ScGeom

from forge_yade.schemas.catalog import CpmValues
from forge_yade.schemas.run_directory import PACKING_FILE
from forge_yade.sim.contact_models.cpm import YADE_NAMES
from forge_yade.sim.packing import generate
from forge_yade.sim.specimen import build
from tests.simulation.examples import arrays, packing_directory, run_values

if TYPE_CHECKING:
    from pathlib import Path

# Steps run on a built specimen to see whether anything moves.
STEPS = 1000


@pytest.fixture(scope="module")
def packing(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a packing directory at the example's solid fraction, 0.6."""
    directory = packing_directory(tmp_path_factory.mktemp("packings"))
    generate(directory)
    return directory


def bonded_pairs(packing: Path, reach: float) -> set[tuple[int, int]]:
    """Return the pairs of spheres closer than `reach` times their radii's sum."""
    found = arrays(packing)
    centers, radii = found["centers"], found["radii"]
    distance = np.linalg.norm(centers[:, None] - centers[None], axis=2)
    within = distance <= reach * (radii[:, None] + radii[None])
    return {(int(i), int(j)) for i, j in zip(*np.nonzero(within), strict=True) if i < j}


@pytest.mark.req("QUAL-2", "ARCH-4")
def test_a_specimen_bonds_exactly_the_pairs_within_its_interaction_radius(
    packing: Path,
) -> None:
    """The right answer is known from the packing's arrays alone."""
    material, numerics = run_values()
    omega = build((packing / PACKING_FILE).read_bytes(), material, numerics)
    real = [i for i in omega.interactions if i.isReal]
    found = {(min(i.id1, i.id2), max(i.id1, i.id2)) for i in real}
    assert found == bonded_pairs(packing, material.interaction_radius)
    assert all(i.phys.isCohesive for i in real)


@pytest.mark.req("QUAL-2")
def test_a_built_specimen_stays_at_rest(packing: Path) -> None:
    """Bonds start without force, overlaps included: nothing moves, to the bit."""
    found = arrays(packing)
    centers, radii = found["centers"], found["radii"]
    distance = np.linalg.norm(centers[:, None] - centers[None], axis=2)
    np.fill_diagonal(distance, np.inf)
    assert (distance < radii[:, None] + radii[None]).any(), "no spheres overlap"
    material, numerics = run_values()
    omega = build((packing / PACKING_FILE).read_bytes(), material, numerics)
    omega.run(STEPS, wait=True)
    moved = np.array([tuple(body.state.pos) for body in omega.bodies])
    assert np.array_equal(moved, centers)
    assert utils.kineticEnergy() == 0


@pytest.mark.req("ARCH-3")
def test_every_setting_reaches_yade(packing: Path) -> None:
    """Each material value, the time step and the damping, with none left out."""
    material, numerics = run_values()
    assert set(CpmValues.model_fields) == {
        *YADE_NAMES,
        "contact_model",
        "interaction_radius",
    }
    omega = build((packing / PACKING_FILE).read_bytes(), material, numerics)
    made = omega.materials[0]
    for ours, yade in YADE_NAMES.items():
        assert getattr(made, yade) == getattr(material, ours), ours
    assert omega.dt == numerics.time_step_factor * utils.PWaveTimeStep()
    assert omega.engines[-1].damping == numerics.damping


@pytest.mark.req("ARCH-4")
def test_bonds_reach_further_only_while_the_specimen_is_built(packing: Path) -> None:
    """After the bonding step, only spheres that touch make new contacts."""
    material, numerics = run_values()
    omega = build((packing / PACKING_FILE).read_bytes(), material, numerics)
    bounds = omega.engines[1].boundDispatcher.functors[0]
    geometry = omega.engines[2].geomDispatcher.functors[0]
    assert bounds.aabbEnlargeFactor == Bo1_Sphere_Aabb().aabbEnlargeFactor
    assert (
        geometry.interactionDetectionFactor
        == Ig2_Sphere_Sphere_ScGeom().interactionDetectionFactor
    )
