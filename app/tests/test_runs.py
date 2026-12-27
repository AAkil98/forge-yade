# SPDX-License-Identifier: MIT
"""Reading a simulation's files, forge_app/runs.py and forge_app/snapshots.py."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Any

import numpy as np
import pytest
from forge_app.errors import CantOpenError
from forge_app.runs import open_run
from forge_app.snapshots import DAMAGE, read_snapshot, stress_colouring
from forge_app.units import written

from tests.conftest import EXAMPLES, REPO

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


def change(path: Path, *keys: str, to: object) -> None:
    """Change one value of a JSON file."""
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    inner = found
    for key in keys[:-1]:
        inner = inner[key]
    inner[keys[-1]] = to
    path.write_text(json.dumps(found), encoding="utf-8")


@pytest.mark.req("APP-8")
def test_the_curve_is_named_and_measured_as_its_test_says(
    run: Path, tests: Path
) -> None:
    """Its axes' names, their units, and which way they point."""
    found = open_run(run, tests)
    assert (found.x.label, found.x.unit) == ("Compressive strain", "%")
    assert (found.y.label, found.y.unit) == ("Compressive stress", "MPa")
    assert found.x.values == pytest.approx([0, 6.25e-5, 1.25e-4])
    assert found.y.values == pytest.approx([0, 0.4120005, 0.82395025])
    assert not np.signbit(found.x.values).any()
    assert found.others == ()
    assert found.steps.tolist() == [0, 100, 200]


@pytest.mark.req("APP-8")
def test_another_kind_of_test_shows_its_own(run: Path) -> None:
    """One that the app has never heard of: forge's example of bending."""
    others = REPO / "tests" / "examples" / "test-plugins" / "1"
    change(
        run / "inputs.json",
        "identity",
        "protocol",
        "loading",
        to="three-point-bending",
    )
    (run / "series.csv").write_text(
        "step,time,deflection,force\n0,0.0,0.0,0.0\n100,1e-5,-1e-5,-120.0\n"
    )
    found = open_run(run, others)
    assert found.test == "Three-point bending"
    assert {found.x.label, found.y.label} == {"Deflection", "Force"}


@pytest.mark.req("APP-3", "APP-11")
def test_the_material_shows_its_mark(run: Path, tests: Path) -> None:
    """In words: where it's from, and that nothing was checked."""
    found = open_run(run, tests)
    assert found.material == "cc-400-cpm"
    assert found.mark == "Given, from the literature. Nothing was checked here"


def test_a_place_on_the_curve_and_a_snapshot_go_together(
    run: Path, tests: Path
) -> None:
    """The last row by a snapshot's step, and the snapshot nearest to a row."""
    (run / "snapshots" / "000000100.vtp").unlink()
    found = open_run(run, tests)
    assert [frame.step for frame in found.frames] == [0, 200]
    assert [found.row(step) for step in (0, 99, 100, 200, 999)] == [0, 0, 1, 2, 2]
    assert [found.nearest_frame(row) for row in (0, 2)] == [0, 1]


def test_a_failed_simulation_opens_and_says_why(run: Path, tests: Path) -> None:
    """With what it had when it stopped."""
    (run / "provenance.json").unlink()
    shutil.copy(EXAMPLES / "failed-run" / "failure.json", run)
    reason = json.loads((run / "failure.json").read_text(encoding="utf-8"))["message"]
    assert open_run(run, tests).ending == f"Failed: {reason.rstrip('.')}"


def test_opening_a_simulation_changes_nothing(run: Path, tests: Path) -> None:
    """Not a file more, and not a byte."""

    def held() -> dict[Path, bytes]:
        return {path: path.read_bytes() for path in run.rglob("*") if path.is_file()}

    before = held()
    for frame in open_run(run, tests).frames:
        read_snapshot(frame.path)
    assert held() == before


def not_ended(run: Path) -> None:
    """As it is while it runs."""
    (run / "provenance.json").unlink()


def cut_short(run: Path) -> None:
    """As a copy that stopped half way."""
    (run / "inputs.json").write_text('{"format": "run-dir', encoding="utf-8")


BROKEN: dict[str, tuple[Callable[[Path], object], str]] = {
    "another folder": (lambda run: (run / "inputs.json").unlink(), "isn't a sim"),
    "not ended": (not_ended, "hasn't ended"),
    "no snapshots": (lambda run: shutil.rmtree(run / "snapshots"), "no snapshots"),
    "cut short": (cut_short, "can't be read"),
    "no curve": (lambda run: (run / "series.csv").unlink(), "series.csv"),
    "an empty curve": (
        lambda run: (run / "series.csv").write_text("step,axial_strain\n"),
        "no rows",
    ),
    "another curve": (
        lambda run: (run / "series.csv").write_text("step,force\n0,1.0\n"),
        "axial_strain",
    ),
    "a newer format": (
        lambda run: change(run / "inputs.json", "format", to="run-directory/2"),
        "run-directory/2",
    ),
    "a test that isn't here": (
        lambda run: change(
            run / "inputs.json", "identity", "protocol", "loading", to="torsion"
        ),
        "torsion",
    ),
    "a test's name that leads elsewhere": (
        lambda run: change(
            run / "inputs.json", "identity", "protocol", "loading", to="../../x"
        ),
        "isn't the name of a kind of test",
    ),
    "a material of unknown origin": (
        lambda run: change(
            run / "inputs.json", "description", "origin", "kind", to="dream"
        ),
        "dream",
    ),
}


@pytest.mark.req("APP-13")
@pytest.mark.parametrize(("damage", "says"), BROKEN.values(), ids=BROKEN)
def test_what_cant_be_opened_gets_its_three_answers(
    run: Path, tests: Path, damage: Callable[[Path], object], says: str
) -> None:
    """What happened, what it means, and what to do next."""
    damage(run)
    with pytest.raises(CantOpenError) as caught:
        open_run(run, tests)
    assert says in caught.value.what
    assert caught.value.means
    assert caught.value.then


# Snapshots.


@pytest.mark.req("APP-26")
def test_a_snapshot_holds_what_forge_wrote(run: Path, tests: Path) -> None:
    """The last of forge's example: its upper layer has broken off."""
    found = read_snapshot(open_run(run, tests).frames[-1].path)
    assert found.centers.shape == (12, 3)
    assert set(found.radii) == {0.005}
    assert found.components == ("xx", "yy", "zz", "xy", "yz", "xz")
    assert found.stress[:, 2].min() == pytest.approx(-2.5e6)
    assert found.bonds.shape == (20, 2)
    assert sorted(set(found.bond_damage)) == [0.0, 1.0]
    assert found.damage.max() == pytest.approx(1 / 3)
    assert DAMAGE.values(found) is found.damage


@pytest.mark.req("APP-13")
@pytest.mark.parametrize("damage", ["gone", "cut short", "empty"])
def test_a_snapshot_that_cant_be_read_gets_its_three_answers(
    run: Path, damage: str
) -> None:
    """Whether it's missing or damaged."""
    path = run / "snapshots" / "000000100.vtp"
    held = path.read_bytes()
    path.unlink()
    if damage != "gone":
        path.write_bytes(held[: len(held) // 3] if damage == "cut short" else b"")
    with pytest.raises(CantOpenError, match=r"000000100\.vtp can't be read"):
        read_snapshot(path)


def test_a_stresss_scale_is_the_same_all_along(run: Path, tests: Path) -> None:
    """As far in tension as in compression, and named for what it is."""
    frames = open_run(run, tests).frames
    names = read_snapshot(frames[0].path).components
    along, shear = (stress_colouring(index, names, frames) for index in (2, 5))
    assert (along.low, along.high) == (-5.0, 5.0)
    assert along.title == "Stress zz: negative is compression, positive is tension"
    assert along.marks == ("-5 MPa or less", "0", "5 MPa or more")
    assert (shear.high, shear.title) == (0.2, "Stress xz: a shear stress")
    values = along.values(read_snapshot(frames[-1].path))
    assert values.min() == pytest.approx(-2.5)


def test_an_unloaded_specimen_still_has_a_scale(run: Path, tests: Path) -> None:
    """Rather than one from 0 to 0."""
    frames = open_run(run, tests).frames[:1]
    assert stress_colouring(0, ("xx",), frames).high == 1.0


@pytest.mark.parametrize(
    ("value", "unit", "text"),
    [
        (0.0, "%", "0.00 %"),
        (0.65678, "%", "0.657 %"),
        (-7.389, "MPa", "-7.39 MPa"),
        (12345.6, "N", "12,346 N"),
        (0.0003341, "ms", "0.000334 ms"),
        (0.25, "1", "0.250"),
        (float("nan"), "MPa", "none MPa"),
    ],
)
def test_numbers_have_three_digits_and_their_unit(
    value: float, unit: str, text: str
) -> None:
    """Never an exponent, which not everybody reads."""
    assert written(value, unit) == text
