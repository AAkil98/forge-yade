# SPDX-License-Identifier: MIT
"""Unit tests of snapshots, src/forge_yade/sim/snapshots.py (decision 0033).

They write made-up specimens, so they need no YADE, and read them back with VTK.
The simulation tests compare with YADE's own scene
(tests/simulation/test_snapshots.py).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from forge_yade.schemas.run_directory import (
    BOND_ARRAYS,
    SPHERE_ARRAYS,
    STRESS_COMPONENTS,
    snapshot_name,
)
from forge_yade.sim.loading import Run
from forge_yade.sim.snapshots import FIRST_INTERVAL, MOST, Snapshot, Snapshots, write
from tests.snapshots import read_back

START = 1
"""A built specimen's step: bonding takes one."""

MADE_UP = Snapshot(
    step=1201,
    time=0.1 + 0.2,
    centers=np.array([[0.0, -0.0, 1 / 3], [1e-300, 0.1, 0.2], [5e-324, 1e300, 2.0]]),
    radii=np.array([0.1, 1 / 3, 2 / 3]),
    stress=np.arange(18.0).reshape(3, 6) / -7,
    bonds=np.array([[0, 1], [0, 2]]),
    damage=np.array([0.1, 1.0]),
)
"""Three spheres, the first bonded to both others, with awkward numbers."""


EXAMPLES = Path(__file__).resolve().parents[1] / "examples/run-directory/1/snapshots"
"""Snapshots for the example run, `complete-run`, which the app's tests open."""


def example(step: int) -> Snapshot:
    """Return the example's specimen: twelve spheres, whose upper half breaks off.

    To write its files again, call `write(EXAMPLES / snapshot_name(step), ...)`
    for the steps of the example run's `series.csv`.
    """
    loaded = step / 200
    grid = np.stack(np.meshgrid(range(2), range(2), range(3), indexing="ij"), -1)
    centers = grid.reshape(-1, 3) * 0.01 + 0.005
    apart = np.linalg.norm(centers[:, None] - centers, axis=-1)
    bonds = np.argwhere(np.triu(np.isclose(apart, 0.01)))
    upper = centers[:, 2] == centers[:, 2].max()
    moved = centers + loaded * np.outer(upper, [0.002, 0.0, -0.001])
    stress = np.zeros((len(centers), 6))
    stress[:, 2] = -1e6 * loaded * (1 + centers[:, 0] / 0.01)
    stress[:, 5] = 2e5 * loaded
    return Snapshot(
        step=step,
        time=step * 1.25e-7,
        centers=moved,
        radii=np.full(len(centers), 0.005),
        stress=stress,
        bonds=bonds,
        damage=loaded * (upper[bonds[:, 0]] != upper[bonds[:, 1]]),
    )


def same(found: np.ndarray[Any, Any], expected: np.ndarray[Any, Any]) -> bool:
    """Whether two arrays are the same to the bit, their types and signs included."""
    return (
        found.dtype == expected.dtype
        and found.shape == expected.shape
        and found.tobytes() == expected.tobytes()
    )


@pytest.mark.req("APP-26", "DATA-5")
def test_vtk_reads_back_every_number_to_the_bit(tmp_path: Path) -> None:
    """Zeros with a sign, and the smallest and largest numbers, included."""
    path = tmp_path / snapshot_name(MADE_UP.step)
    write(path, MADE_UP)
    found = read_back(path)
    assert same(found.points, MADE_UP.centers)
    assert same(found.lines, MADE_UP.bonds)
    assert same(found.of_points["radius"], MADE_UP.radii)
    assert same(found.of_points["stress"], MADE_UP.stress)
    assert same(found.of_lines["damage"], MADE_UP.damage)
    assert (found.step, found.times) == (MADE_UP.step, (MADE_UP.time,))


@pytest.mark.req("DATA-5", "EXP-2")
def test_a_file_holds_the_arrays_that_the_schemas_define(tmp_path: Path) -> None:
    """In their order, so what's defined with a unit is what's there."""
    write(tmp_path / "one.vtp", MADE_UP)
    found = read_back(tmp_path / "one.vtp")
    assert list(found.of_points) == [array.name for array in SPHERE_ARRAYS]
    assert list(found.of_lines) == [array.name for array in BOND_ARRAYS]
    assert found.components == STRESS_COMPONENTS
    shapes = {"(n,)": (3,), "(n, 6)": (3, 6), "(m,)": (2,)}
    arrays = [*found.of_points.values(), *found.of_lines.values()]
    for defined, array in zip((*SPHERE_ARRAYS, *BOND_ARRAYS), arrays, strict=True):
        assert array.dtype.name == defined.dtype
        assert array.shape == shapes[defined.shape]


@pytest.mark.req("APP-26")
def test_a_spheres_damage_is_the_mean_of_its_bonds(tmp_path: Path) -> None:
    """And 0 for one without a bond."""
    lonely = replace(MADE_UP, bonds=MADE_UP.bonds[:1], damage=MADE_UP.damage[:1])
    for snapshot, expected in ((MADE_UP, [0.55, 0.1, 1.0]), (lonely, [0.1, 0.1, 0.0])):
        path = tmp_path / f"{len(snapshot.bonds)}.vtp"
        write(path, snapshot)
        assert read_back(path).of_points["damage"].tolist() == expected


@pytest.mark.req("APP-26")
def test_a_specimen_without_bonds_can_be_read(tmp_path: Path) -> None:
    """An empty array has no block at all."""
    none = replace(MADE_UP, bonds=np.empty((0, 2), dtype=np.int64), damage=np.empty(0))
    write(tmp_path / "none.vtp", none)
    found = read_back(tmp_path / "none.vtp")
    assert same(found.points, MADE_UP.centers)
    assert (len(found.lines), len(found.of_lines["damage"])) == (0, 0)


@pytest.mark.req("REPRO-4")
def test_the_same_specimen_gives_the_same_bytes(tmp_path: Path) -> None:
    """So a run's outputs can be compared by checksum. Nothing else is left."""
    for name in ("a.vtp", "b.vtp"):
        write(tmp_path / name, MADE_UP)
    assert (tmp_path / "a.vtp").read_bytes() == (tmp_path / "b.vtp").read_bytes()
    assert {path.name for path in tmp_path.iterdir()} == {"a.vtp", "b.vtp"}


@pytest.mark.req("APP-26")
def test_a_file_has_its_name_only_once_its_complete(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Whoever follows a run never opens half of one."""
    seen = []
    replaced = type(tmp_path).replace

    def watched(self: Path, target: Path) -> Path:
        seen.append((target.exists(), self.read_bytes()))
        return replaced(self, target)

    monkeypatch.setattr(type(tmp_path), "replace", watched)
    write(tmp_path / "one.vtp", MADE_UP)
    assert seen == [(False, (tmp_path / "one.vtp").read_bytes())]


@pytest.mark.req("APP-26", "APP-30")
def test_the_examples_are_what_forge_writes(tmp_path: Path) -> None:
    """So the app, whose tests open them, is tested on forge's own files."""
    steps = [0, 100, 200]
    assert sorted(path.name for path in EXAMPLES.iterdir()) == [
        snapshot_name(step) for step in steps
    ]
    for step in steps:
        write(tmp_path / snapshot_name(step), example(step))
        kept = read_back(EXAMPLES / snapshot_name(step))
        now = read_back(tmp_path / snapshot_name(step))
        assert same(kept.points, now.points)
        assert same(kept.lines, now.lines)
        assert all(
            same(values, now.of_points[name]) for name, values in kept.of_points.items()
        )
        assert same(kept.of_lines["damage"], now.of_lines["damage"])
        assert (kept.step, kept.times) == (now.step, now.times)


# Which ones a run keeps.


class Scene:
    """A stand-in for YADE's `Omega`, whose steps do nothing."""

    def __init__(self) -> None:
        """Start where a built specimen does."""
        self.iter = START

    def run(self, steps: int, *, wait: bool) -> None:
        """Run some steps."""
        assert wait
        self.iter += steps


def kept(folder: Path, length: int, advance: int) -> list[int]:
    """Return the steps kept by a test of this length, which advances by so many."""
    scene: Any = Scene()
    snapshots = Snapshots(folder, lambda: replace(MADE_UP, step=scene.iter))
    run = Run(scene, START + length, (), lambda _: None, snapshots)
    while scene.iter < START + length:
        run.advance(min(advance, START + length - scene.iter))
    snapshots.finish()
    names = sorted(path.name for path in folder.iterdir())
    steps = [int(name.removesuffix(".vtp")) for name in names]
    assert names == [snapshot_name(step) for step in steps]
    return steps


HALF = FIRST_INTERVAL * MOST // 2
"""The steps from which a run keeps over half of the most."""


@pytest.mark.req("APP-26")
@pytest.mark.parametrize(
    "length",
    [
        *(0, 1, FIRST_INTERVAL - 1, FIRST_INTERVAL, FIRST_INTERVAL + 1),
        *(HALF - 1, HALF, 2 * HALF - 100, 2 * HALF - 1, 2 * HALF, 2 * HALF + 1),
        *(4 * HALF, 21_400, 196_400, 1_234_567),
    ],
)
def test_a_run_keeps_enough_snapshots_and_never_too_many(
    tmp_path: Path, length: int
) -> None:
    """Evenly spaced, with the start and the end, however long the test takes."""
    steps = kept(tmp_path / "snapshots", length, advance=100)
    assert (steps[0], steps[-1]) == (START, START + length)
    assert len(steps) <= MOST
    if length >= HALF:
        assert len(steps) > MOST // 2
    spaces = np.diff(steps)
    if len(spaces) > 1:
        assert set(spaces[:-1]) == {spaces[0]}
        assert spaces[-1] <= spaces[0]
        assert spaces[0] % FIRST_INTERVAL == 0


@pytest.mark.req("APP-9", "APP-26")
@pytest.mark.parametrize("advance", [1, 7, 150, 30_000])
def test_a_plugin_cant_change_which_are_kept(tmp_path: Path, advance: int) -> None:
    """Whatever steps it asks for: `run.advance` stops where one is due."""
    found = kept(tmp_path / "found", 30_000, advance)
    assert found == kept(tmp_path / "expected", 30_000, advance=100)


@pytest.mark.req("APP-26")
def test_the_end_isnt_saved_twice(tmp_path: Path) -> None:
    """A test can end just where one was due."""
    assert kept(tmp_path / "snapshots", 200, advance=100) == [1, 101, 201]
