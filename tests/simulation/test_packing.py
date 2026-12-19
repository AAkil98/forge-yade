# SPDX-License-Identifier: MIT
"""Simulation tests of packings grown in the box (src/forge_yade/sim/packing.py).

They grow the example packing in a smaller box (tests/simulation/examples.py).
"""

from __future__ import annotations

import json
import math
from typing import TYPE_CHECKING

import numpy as np
import pytest

from forge_yade.schemas.run_directory import (
    INPUTS_FILE,
    PACKING_ARRAYS,
    PACKING_FILE,
    PackingIdentity,
)
from forge_yade.sim import FailedError
from forge_yade.sim.packing import generate, sphere_count
from tests.simulation.examples import BOX, arrays, packing_directory

if TYPE_CHECKING:
    from pathlib import Path

    from forge_yade.schemas.catalog import PackingRecipe

# A step limit only a little above the growth's 60 times 200 steps.
MAX_STEPS = 13_000


def recipe_of(directory: Path) -> PackingRecipe:
    """Return the packing's recipe, as validated."""
    data = json.loads((directory / INPUTS_FILE).read_text(encoding="utf-8"))
    return PackingIdentity.model_validate_json(json.dumps(data["identity"])).recipe


@pytest.mark.req("QUAL-2", "EXP-8", "ARCH-2", "DATA-5")
def test_a_packing_fills_its_box_to_its_solid_fraction(tmp_path: Path) -> None:
    """To the nearest sphere, with every centre inside the box (decision 0009)."""
    directory = packing_directory(tmp_path)
    generate(directory)
    assert {path.name for path in directory.iterdir()} == {INPUTS_FILE, PACKING_FILE}
    found = arrays(directory)
    assert set(found) == {array.name for array in PACKING_ARRAYS}
    centers, radii = found["centers"], found["radii"]
    assert (centers.dtype, radii.dtype) == (np.float64, np.float64)
    count = sphere_count(recipe_of(directory))
    assert (centers.shape, radii.shape) == ((count, 3), (count,))
    solid_fraction = (4 / 3 * math.pi * radii**3).sum() / BOX**3
    assert abs(solid_fraction - 0.6) <= 0.6 / count
    assert ((centers > 0) & (centers < BOX)).all()


@pytest.mark.req("REPRO-10", "QUAL-2")
def test_the_same_inputs_give_the_same_bytes(tmp_path: Path) -> None:
    """R2, on one thread, in the same environment and machine."""
    first, second = packing_directory(tmp_path), packing_directory(tmp_path)
    generate(first)
    generate(second)
    assert (first / PACKING_FILE).read_bytes() == (second / PACKING_FILE).read_bytes()


@pytest.mark.req("REPRO-3")
def test_another_seed_places_the_same_spheres_elsewhere(tmp_path: Path) -> None:
    """YADE's makeCloud spreads the radii evenly, so only the positions change."""
    first, second = packing_directory(tmp_path, 1), packing_directory(tmp_path, 2)
    generate(first)
    generate(second)
    one, two = arrays(first), arrays(second)
    assert np.array_equal(np.sort(one["radii"]), np.sort(two["radii"]))
    assert not np.array_equal(one["centers"], two["centers"])


@pytest.mark.req("EXP-11", "QUAL-2")
def test_a_loose_packing_ends_once_no_spheres_touch(tmp_path: Path) -> None:
    """With no contacts, the unbalanced force is NaN: that alone never ends it."""
    directory = packing_directory(tmp_path, solid_fraction=0.4, max_steps=20_000)
    generate(directory)
    found = arrays(directory)
    centers, radii = found["centers"], found["radii"]
    gaps = np.linalg.norm(centers[:, None] - centers[None], axis=2) - (
        radii[:, None] + radii[None]
    )
    np.fill_diagonal(gaps, np.inf)
    assert gaps.min() >= 0


@pytest.mark.req("EXP-11")
def test_a_packing_that_cant_settle_fails_at_its_step_limit(tmp_path: Path) -> None:
    """The failure names the reason and the step, and no output is written."""
    directory = packing_directory(tmp_path, max_unbalanced=1e-12, max_steps=MAX_STEPS)
    with pytest.raises(FailedError, match="at the step limit") as failed:
        generate(directory)
    assert failed.value.reason == "step-limit"
    assert failed.value.step is not None
    assert failed.value.step <= MAX_STEPS
    assert not (directory / PACKING_FILE).exists()


@pytest.mark.req("EXP-11")
def test_a_packing_fails_when_makecloud_cant_place_every_sphere(
    tmp_path: Path,
) -> None:
    """Spheres placed at nearly their full size can't reach 0.6 at random."""
    directory = packing_directory(tmp_path, start_scale=0.99)
    with pytest.raises(FailedError, match="makeCloud placed") as failed:
        generate(directory)
    assert (failed.value.reason, failed.value.step) == ("error", None)
    assert not (directory / PACKING_FILE).exists()
