# SPDX-License-Identifier: MIT
"""Simulation tests of uniaxial compression, its recorder and runs.

Covers catalog/tests/uniaxial-compression/loading.py, sim/loading.py,
sim/recorders.py and sim/run.py. One packing, grown once for the module in a
40 mm cube (about 540 spheres), is loaded with the example run's material
values, which are made up. The platens move at a strain rate of -1/s, faster
than a real test's, so each test takes seconds.
"""

from __future__ import annotations

import io
import json
import math
import runpy
import shutil
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from yade import utils
from yade.wrapper import Box, Omega, Sphere

from forge_yade.schemas.run_directory import (
    PACKING_FILE,
    SERIES_FILE,
    SNAPSHOTS,
)
from forge_yade.sim import FailedError
from forge_yade.sim.loading import Run, load
from forge_yade.sim.packing import generate
from forge_yade.sim.recorders import series
from forge_yade.sim.run import run
from forge_yade.sim.specimen import build
from tests.simulation.examples import (
    COMPRESSION,
    LOADING,
    MEASURES,
    RUN,
    SEATED_AT_ONCE,
    arrays,
    complete,
    packing_directory,
    run_directory,
    run_values,
)
from tests.snapshots import Untaken

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

KIND = "uniaxial-compression"
"""The kind of test that these tests are for (tests/repo/test_sim.py)."""

SCRIPT = runpy.run_path(str(LOADING))
"""What its `loading.py` defines."""

SIDE = 0.04
RATE = -1.0
FAST: dict[str, Any] = {"strain_rate": RATE, "stop_strain": -2e-3}
"""Made-up protocol settings for a test that stops at a small strain."""

SETTLED = 1e-3
"""The unbalanced force QUAL-2's check relaxes to (decision 0011)."""

TOLERANCE = 0.005
"""How far the platens' stress may be from the contacts' (decision 0011)."""

ALONG = 8
"""How many spheres the lattice has along each edge of its `SIDE` cube."""

PROUD = 2e-5
"""How far a sphere stands out of each end of the lattice, in metres."""

LIMIT = 1001
"""A step limit the fast test passes: rows come at steps 1, 101, ..., 1001."""


@pytest.fixture(scope="module")
def packing(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a complete packing directory: the example's, in a 40 mm cube."""
    directory = packing_directory(tmp_path_factory.mktemp("packings"), box=SIDE)
    generate(directory)
    return complete(directory)


def specimen(packing: Path) -> Omega:
    """Build the example run's specimen from `packing`."""
    material, numerics = run_values()
    return build((packing / PACKING_FILE).read_bytes(), material, numerics)


def protocol(**changes: float) -> dict[str, Any]:
    """Return every setting of the example run's test, with `changes`."""
    given = json.loads(RUN.read_text(encoding="utf-8"))["identity"]["protocol"]
    assert given.pop("loading") == COMPRESSION.name == KIND
    return COMPRESSION.about.complete(given | SEATED_AT_ONCE | changes)


def compress(
    omega: Omega, settings: dict[str, Any], write: Callable[[Sequence[float]], None]
) -> None:
    """Load a specimen as a run does, giving each row to `write`."""
    reports = Run(omega, settings["max_steps"], MEASURES, write, Untaken())
    load(LOADING, omega, settings, reports)


def contact_stress(omega: Omega, packing: Path) -> float:
    """Return the axial stress the contacts carry, worked out apart from forge.

    The spheres' stresses (YADE's `bodyStressTensors`) times their volumes,
    over the specimen's volume: the cross-section from the packing's arrays
    times the gap between the platens' faces.
    """
    found = arrays(packing)
    centers, radii = found["centers"], found["radii"]
    low = (centers - radii[:, None]).min(axis=0)
    high = (centers + radii[:, None]).max(axis=0)
    area = (high[0] - low[0]) * (high[1] - low[1])
    bottom, top = sorted(
        (body for body in omega.bodies if isinstance(body.shape, Box)),
        key=lambda body: body.state.pos[2],
    )
    gap = (top.state.pos[2] - top.shape.extents[2]) - (
        bottom.state.pos[2] + bottom.shape.extents[2]
    )
    tensors = utils.bodyStressTensors()
    carried = sum(
        tensors[body.id][2, 2] * 4 / 3 * math.pi * body.shape.radius**3
        for body in omega.bodies
        if isinstance(body.shape, Sphere)
    )
    return float(carried / (area * gap))


@pytest.mark.req("QUAL-2")
def test_the_platens_measure_the_stress_the_contacts_carry(packing: Path) -> None:
    """At rest part way up the curve, as decision 0011's check sets out."""
    omega = specimen(packing)
    move, strain = SCRIPT["move"], SCRIPT["strain"]
    placed = SCRIPT["place"](omega, protocol()["platens"])
    move(omega, placed, RATE)
    while strain(omega, placed) > 1.5 * FAST["stop_strain"]:
        omega.run(100, wait=True)
    move(omega, placed, 0.0)
    for _ in range(100):
        if utils.unbalancedForce() <= SETTLED:
            break
        omega.run(100, wait=True)
    assert utils.unbalancedForce() <= SETTLED
    carried = contact_stress(omega, packing)
    assert carried < 0
    assert SCRIPT["stress"](omega, placed) == pytest.approx(carried, rel=TOLERANCE)


@pytest.mark.req("QUAL-2")
def test_a_test_stops_once_the_strain_reaches_its_limit(packing: Path) -> None:
    """Rows start at rest and come every `record_every` steps, up to the limit."""
    rows: list[Any] = []
    settings = protocol(**FAST)
    compress(specimen(packing), settings, rows.append)
    assert rows[0][2:] == (0.0, 0.0)
    steps = [row[0] for row in rows]
    assert steps == list(range(steps[0], steps[-1] + 1, settings["record_every"]))
    strains = [row[2] for row in rows]
    assert strains[-1] <= settings["stop_strain"] < min(strains[:-1])


@pytest.mark.req("QUAL-2")
def test_a_test_stops_once_the_stress_falls_past_its_peak(packing: Path) -> None:
    """Strictly below the fraction of the largest stress so far, and no sooner."""
    rows: list[Any] = []
    settings = protocol(strain_rate=RATE, stop_strain=-0.05, stop_after_peak=0.9)
    compress(specimen(packing), settings, rows.append)
    magnitudes = [-row[3] for row in rows]
    peaks = [max(magnitudes[: i + 1]) for i in range(len(magnitudes))]
    assert magnitudes[-1] < settings["stop_after_peak"] * peaks[-1]
    assert all(
        m >= settings["stop_after_peak"] * p
        for m, p in zip(magnitudes[:-1], peaks[:-1], strict=True)
    )
    assert rows[-1][2] > settings["stop_strain"]


SEATED: dict[str, Any] = {
    "stop_strain": -1e-2,
    "stop_after_peak": 0.5,
    "seating_strain": -1e-3,
}
"""Made-up settings: the stress halving ends a test between these strains."""


@pytest.mark.req("QUAL-2")
@pytest.mark.parametrize(
    ("axial_strain", "axial_stress", "ends"),
    [
        (-9e-4, -4e5, False),
        (-1e-3, -4e5, True),
        (-2e-3, -4e5, True),
        (-2e-3, -5e5, False),
        (-1e-2, -1e6, True),
    ],
    ids=[
        "fallen while seating",
        "still fallen once seated",
        "fallen after seating",
        "at the fraction, not below it",
        "at the strain limit",
    ],
)
def test_a_falling_stress_ends_a_test_only_once_seated(
    axial_strain: float, axial_stress: float, *, ends: bool
) -> None:
    """Decision 0016's rule, for a largest stress so far of 1 MPa."""
    ended = SCRIPT["ended"](protocol(**SEATED), axial_strain, axial_stress, 1e6)
    assert ended is ends


def lattice() -> bytes:
    """Return a packing.npz of a cubic lattice that rocks between the platens.

    At each end one sphere stands out by `PROUD`, and the two are at opposite
    edges, so the platens push off-centre. Made here rather than grown, the
    lattice is the same on every architecture.
    """
    radius = SIDE / (2 * ALONG)
    grid = np.arange(ALONG) * 2 * radius + radius
    z, y, x = (axis.ravel() for axis in np.meshgrid(grid, grid, grid, indexing="ij"))
    middle = y == grid[ALONG // 2]
    z[middle & (z == grid[0]) & (x == grid[0])] -= PROUD
    z[middle & (z == grid[-1]) & (x == grid[-1])] += PROUD
    data = io.BytesIO()
    np.savez(data, centers=np.stack([x, y, z], axis=1), radii=np.full(x.size, radius))
    return data.getvalue()


@pytest.mark.req("QUAL-2")
def test_a_specimen_that_rocks_before_its_seated_doesnt_end_the_test() -> None:
    """As in M1's pilot, where decision 0011's rule ended it (decision 0016).

    Until the platens reach the other spheres, the specimen swings away from
    them, and the stress falls to nothing.
    """
    others_reached = -2 * PROUD / SIDE
    old: dict[str, Any] = {
        "strain_rate": RATE,
        "stop_strain": 1.5 * others_reached,
        "stop_after_peak": 0.5,
        "record_every": 20,
    }
    new = old | {"seating_strain": 1.25 * others_reached}
    material, numerics = run_values()
    before: list[Any] = []
    now: list[Any] = []
    compress(build(lattice(), material, numerics), protocol(**old), before.append)
    compress(build(lattice(), material, numerics), protocol(**new), now.append)
    assert before[-1][2] > others_reached
    assert now[: len(before)] == before
    assert now[-1][2] <= new["stop_strain"]
    # The old end missed almost all of the load the specimen goes on to carry.
    assert max(-row[3] for row in now) > 10 * max(-row[3] for row in before)


@pytest.mark.req("EXP-11")
def test_a_test_that_would_pass_its_step_limit_fails(packing: Path) -> None:
    """It fails at the last step it may reach, with the rows up to it."""
    rows: list[Any] = []
    settings = protocol(**FAST, max_steps=LIMIT)
    with pytest.raises(FailedError, match="max_steps") as failed:
        compress(specimen(packing), settings, rows.append)
    assert (failed.value.reason, failed.value.step) == ("step-limit", LIMIT)
    assert rows[-1][0] == LIMIT


@pytest.mark.req("QUAL-2")
def test_the_series_holds_what_the_protocol_measured(
    packing: Path, tmp_path: Path
) -> None:
    """Under its columns' names, to the bit."""
    rows: list[Any] = []
    settings = protocol(**FAST)
    path = tmp_path / SERIES_FILE
    columns = [column.name for column in COMPRESSION.about.series_columns()]
    with series(path, columns) as record:

        def both(row: Sequence[float]) -> None:
            rows.append(row)
            record(row)

        compress(specimen(packing), settings, both)
    header, *lines = path.read_text(encoding="utf-8").splitlines()
    assert header.split(",") == columns
    read = [line.split(",") for line in lines]
    assert [(int(s), float(t), float(e), float(p)) for s, t, e, p in read] == rows


@pytest.mark.req("REPRO-10")
def test_a_run_writes_the_same_series_twice(packing: Path, tmp_path: Path) -> None:
    """R2 in one process: the same inputs give the same bytes, on one thread."""
    first = run_directory(tmp_path / "first", packing, protocol=FAST)
    second = run_directory(tmp_path / "second", packing, protocol=FAST)
    run(first, packing, LOADING, MEASURES)
    run(second, packing, LOADING, MEASURES)
    assert (first / SERIES_FILE).read_bytes() == (second / SERIES_FILE).read_bytes()


def files(root: Path) -> dict[Path, tuple[bytes, int]]:
    """Return every file under `root`, with its bytes and modification time."""
    return {
        path: (path.read_bytes(), path.stat().st_mtime_ns)
        for path in root.rglob("*")
        if path.is_file()
    }


@pytest.mark.req("ARCH-2")
def test_a_run_writes_only_into_its_run_directory(
    packing: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Its packing, its store and the working folder are left as they were."""
    monkeypatch.chdir(tmp_path)
    directory = run_directory(tmp_path / "runs", packing, protocol=FAST)
    before = files(packing) | files(tmp_path)
    run(directory, packing, LOADING, MEASURES)
    after = files(packing) | files(tmp_path)
    assert before.keys() <= after.keys()
    changed = {path for path, found in after.items() if before.get(path) != found}
    snapshots = set((directory / SNAPSHOTS).iterdir())
    assert snapshots
    assert changed == {directory / SERIES_FILE} | snapshots


@pytest.mark.req("REPRO-5", "ARCH-3")
def test_a_run_on_other_threads_than_its_inputs_ask_for_fails(
    packing: Path, tmp_path: Path
) -> None:
    """The tests' YADE runs on one thread, and these inputs ask for two."""
    directory = run_directory(tmp_path, packing, numerics={"threads": 2})
    with pytest.raises(FailedError, match="YADE runs on 1") as failed:
        run(directory, packing, LOADING, MEASURES)
    assert failed.value.reason == "error"
    assert not (directory / SERIES_FILE).exists()


@pytest.mark.req("ARCH-2")
def test_a_run_refuses_a_packing_its_inputs_do_not_name(
    packing: Path, tmp_path: Path
) -> None:
    """The packing is checked by its ID before anything is built."""
    other = packing_directory(tmp_path, seed=2, box=SIDE)
    directory = run_directory(tmp_path, packing, protocol=FAST)
    with pytest.raises(FailedError, match="inputs name") as failed:
        run(directory, other, LOADING, MEASURES)
    assert failed.value.reason == "error"
    assert not (directory / SERIES_FILE).exists()


@pytest.mark.req("ARCH-2")
def test_a_run_refuses_a_packing_that_changed_since_it_was_complete(
    packing: Path, tmp_path: Path
) -> None:
    """The packing is checked by its checksum before anything is built."""
    copy = shutil.copytree(packing, tmp_path / packing.name)
    data = bytearray((copy / PACKING_FILE).read_bytes())
    data[-1] ^= 1
    (copy / PACKING_FILE).write_bytes(bytes(data))
    directory = run_directory(tmp_path / "runs", copy, protocol=FAST)
    with pytest.raises(FailedError, match="doesn't match its checksum") as failed:
        run(directory, copy, LOADING, MEASURES)
    assert failed.value.reason == "error"
    assert not (directory / SERIES_FILE).exists()
