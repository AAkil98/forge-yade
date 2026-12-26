# SPDX-License-Identifier: MIT
"""Simulation tests of snapshots: what they hold of YADE's scene (decision 0033).

Covers sim/snapshots.py, `snapshot` of sim/specimen.py and `bonds` of
sim/contact_models/cpm.py. One packing, grown once for the module in a 40 mm
cube (about 540 spheres), is compressed at -1/s, past its peak, with made-up
material values, as in test_compression.py.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from yade.wrapper import CpmPhys, Omega, Sphere

from forge_yade.schemas.run_directory import (
    PACKING_FILE,
    SERIES_FILE,
    SNAPSHOTS,
    STRESS_COMPONENTS,
    snapshot_name,
)
from forge_yade.sim import specimen
from forge_yade.sim.loading import Run, load
from forge_yade.sim.packing import generate
from forge_yade.sim.run import run
from forge_yade.sim.snapshots import Snapshot, Snapshots
from tests.simulation.examples import (
    COMPRESSION,
    LOADING,
    MEASURES,
    RUN,
    arrays,
    complete,
    packing_directory,
    run_directory,
    run_values,
)
from tests.snapshots import Untaken, read_back

if TYPE_CHECKING:
    from pathlib import Path

SIDE = 0.04
SEATED = {"seating_strain": -1e-3}
QUICK: dict[str, Any] = {"strain_rate": -1.0, "stop_strain": -2e-3, **SEATED}
"""A test that ends early, for what doesn't need the peak."""


@pytest.fixture(scope="module")
def packing(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a complete packing directory, made once for the module."""
    directory = packing_directory(tmp_path_factory.mktemp("packings"), box=SIDE)
    generate(directory)
    return complete(directory)


def protocol(**changes: float) -> dict[str, Any]:
    """Return every setting of the example run's test, with `changes`."""
    given = json.loads(RUN.read_text(encoding="utf-8"))["identity"]["protocol"]
    del given["loading"]
    return COMPRESSION.about.complete(given | changes)


@dataclass(frozen=True)
class Truth:
    """What YADE itself says of the specimen at a step."""

    centers: list[tuple[float, ...]]
    radii: list[float]
    bonds: list[tuple[int, int, float]]


def truth(omega: Omega) -> Truth:
    """Read the scene directly, body by body and contact by contact."""
    found = [body for body in omega.bodies if isinstance(body.shape, Sphere)]
    # A body's number in YADE is its row in the file: the spheres come first.
    assert [body.id for body in found] == list(range(len(found)))
    bonds = [
        (*sorted((contact.id1, contact.id2)), contact.phys.omega)
        for contact in omega.interactions
        if isinstance(contact.phys, CpmPhys) and contact.phys.isCohesive
    ]
    return Truth(
        [tuple(body.state.pos) for body in found],
        [body.shape.radius for body in found],
        sorted(bonds),
    )


@dataclass(frozen=True)
class Loaded:
    """A specimen compressed past its peak, with its snapshots."""

    folder: Path
    truths: dict[int, Truth]
    rows: list[Any]


@pytest.fixture(scope="module")
def loaded(packing: Path, tmp_path_factory: pytest.TempPathFactory) -> Loaded:
    """Compress a specimen, noting what YADE says at each snapshot."""
    omega = specimen.build((packing / PACKING_FILE).read_bytes(), *run_values())
    truths: dict[int, Truth] = {}
    rows: list[Any] = []

    def noted() -> Snapshot:
        truths[omega.iter] = truth(omega)
        return specimen.snapshot(omega)

    folder = tmp_path_factory.mktemp("loaded") / SNAPSHOTS
    settings = protocol(strain_rate=-1.0, **SEATED)
    snapshots = Snapshots(folder, noted)
    reports = Run(omega, settings["max_steps"], MEASURES, rows.append, snapshots)
    load(LOADING, omega, settings, reports)
    snapshots.finish()
    assert min(row[3] for row in rows) < rows[-1][3], "it stopped before its peak"
    return Loaded(folder, truths, rows)


@pytest.mark.req("APP-26", "QUAL-2")
def test_a_snapshot_holds_yades_own_positions_sizes_and_bonds(loaded: Loaded) -> None:
    """Read back with VTK, to the bit, from the start to past the peak."""
    names = sorted(path.name for path in loaded.folder.iterdir())
    assert names[0] == snapshot_name(1)
    assert names[-1] == snapshot_name(loaded.rows[-1][0])
    for name in names:
        found = read_back(loaded.folder / name)
        yade = loaded.truths[found.step]
        assert name == snapshot_name(found.step)
        assert found.points.tolist() == [list(center) for center in yade.centers]
        assert found.of_points["radius"].tolist() == yade.radii
        assert found.lines.tolist() == [list(bond[:2]) for bond in yade.bonds]
        assert found.of_lines["damage"].tolist() == [bond[2] for bond in yade.bonds]


@pytest.mark.req("APP-26", "QUAL-2")
def test_the_first_is_the_packing_at_rest(loaded: Loaded, packing: Path) -> None:
    """Whole and without stress, its spheres in the packing's order."""
    first = read_back(loaded.folder / snapshot_name(1))
    assert np.array_equal(first.of_points["radius"], arrays(packing)["radii"])
    assert np.array_equal(first.points, arrays(packing)["centers"])
    assert not first.of_points["stress"].any()
    assert not first.of_lines["damage"].any()


@pytest.mark.req("APP-26", "QUAL-2")
def test_bonds_get_damaged_and_none_disappears(loaded: Loaded) -> None:
    """CPM keeps every bond, so a broken one shows by its damage (0033)."""
    files = [read_back(path) for path in sorted(loaded.folder.iterdir())]
    damage = [found.of_lines["damage"] for found in files]
    for found, earlier, later in zip(files[1:], damage, damage[1:], strict=False):
        assert np.array_equal(found.lines, files[0].lines)
        assert (later >= earlier).all()
    assert damage[-1].max() <= 1
    assert (damage[-1] > 0.9).any()  # noqa: PLR2004 - all but broken


@pytest.mark.req("APP-26", "QUAL-2")
def test_the_spheres_stress_agrees_with_the_platens(loaded: Loaded) -> None:
    """Averaged over the specimen, while it's whole: the same load, seen twice.

    The mean of the spheres' stresses, by volume, times their share of the
    specimen's, is the stress that its faces carry (Love and Weber).
    """
    platens = {row[0]: row[3] for row in loaded.rows}
    peak = min(platens.values())
    before = min(step for step, stress in platens.items() if stress == peak)
    compared = 0
    for path in sorted(loaded.folder.iterdir()):
        found = read_back(path)
        stress = platens[found.step]
        if found.step > before or not 0.3 * peak > stress > 0.8 * peak:
            continue
        radii = found.of_points["radius"]
        low = (found.points - radii[:, None]).min(axis=0)
        high = (found.points + radii[:, None]).max(axis=0)
        volumes = 4 / 3 * np.pi * radii**3
        axial = found.of_points["stress"][:, STRESS_COMPONENTS.index("zz")]
        mean = (axial * volumes).sum() / np.prod(high - low)
        assert mean == pytest.approx(stress, rel=0.03)
        compared += 1
    assert compared >= 3  # noqa: PLR2004 - enough to see a trend


@pytest.mark.req("REPRO-4", "ARCH-2")
def test_snapshots_dont_change_the_curve(packing: Path, tmp_path: Path) -> None:
    """The same test without any gives the same rows, to the bit."""
    settings = protocol(**QUICK)
    series = []
    for taken in (True, False):
        omega = specimen.build((packing / PACKING_FILE).read_bytes(), *run_values())
        rows: list[Any] = []
        read = lambda omega=omega: specimen.snapshot(omega)  # noqa: E731 - one use
        snapshots = Snapshots(tmp_path / SNAPSHOTS, read) if taken else Untaken()
        reports = Run(omega, settings["max_steps"], MEASURES, rows.append, snapshots)
        load(LOADING, omega, settings, reports)
        series.append(rows)
    assert series[0] == series[1]
    assert len(list((tmp_path / SNAPSHOTS).iterdir())) > 1


@pytest.mark.req("REPRO-4", "REPRO-10")
def test_two_identical_runs_give_identical_snapshots(
    packing: Path, tmp_path: Path
) -> None:
    """R2, as for `series.csv`: every output, by its bytes."""
    found = []
    for name in ("first", "second"):
        directory = run_directory(tmp_path / name, packing, protocol=QUICK)
        run(directory, packing, LOADING, MEASURES)
        assert (directory / SERIES_FILE).is_file()
        folder = directory / SNAPSHOTS
        found.append({path.name: path.read_bytes() for path in folder.iterdir()})
    assert found[0] == found[1]
    assert len(found[0]) > 1
