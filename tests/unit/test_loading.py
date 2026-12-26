# SPDX-License-Identifier: MIT
"""Unit tests of what a test's `loading.py` reports to, src/forge_yade/sim/loading.py.

A stand-in takes the place of YADE's scene, so they need no YADE. The
simulation tests load real specimens (tests/simulation/test_compression.py).
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.sim import FailedError
from forge_yade.sim.loading import Run, load
from tests.snapshots import Untaken

if TYPE_CHECKING:
    from pathlib import Path

MEASURES = ("deflection", "force")
LIMIT = 100


class Scene:
    """A stand-in for YADE's `Omega`: its steps take 1 µs and do nothing."""

    def __init__(self) -> None:
        """Start at step 0."""
        self.iter = 0
        self.waited: list[bool] = []

    @property
    def time(self) -> float:
        """The simulated time."""
        return self.iter * 1e-6

    def run(self, steps: int, *, wait: bool) -> None:
        """Run some steps."""
        self.iter += steps
        self.waited.append(wait)


def made(max_steps: int = LIMIT) -> tuple[Any, Run, list[tuple[float, ...]]]:
    """Return a scene, what a test on it reports to, and the rows it records."""
    scene: Any = Scene()
    rows: list[Any] = []
    return scene, Run(scene, max_steps, MEASURES, rows.append, Untaken()), rows


def loaded(tmp_path: Path, body: str) -> tuple[Any, list[tuple[float, ...]]]:
    """Run a made-up `loading.py` whose `load` does this."""
    script = tmp_path / "loading.py"
    lines = "".join(f"    {line}\n" for line in body.splitlines())
    script.write_text(f"def load(omega, settings, run):\n{lines}")
    scene, run, rows = made()
    load(script, scene, {"every": 40}, run)
    return scene, rows


@pytest.mark.req("APP-9", "DATA-5")
def test_a_row_is_the_step_the_time_and_the_measures_in_order(tmp_path: Path) -> None:
    """In `test.toml`'s order, whatever order the script gives them in."""
    body = """\
run.record(force=0, deflection=0.0)
run.advance(settings["every"])
run.record(force=2.5, deflection=1e-3)"""
    scene, rows = loaded(tmp_path, body)
    assert rows == [(0, 0.0, 0.0, 0.0), (40, 40 * 1e-6, 1e-3, 2.5)]
    assert [type(value) for value in rows[0]] == [int, float, float, float]
    assert scene.waited == [True]


@pytest.mark.req("EXP-11")
def test_steps_that_would_pass_the_limit_arent_run() -> None:
    """The run fails at the last step it reached; the limit itself is allowed."""
    scene, run, _ = made()
    run.advance(LIMIT - 1)
    with pytest.raises(FailedError, match="2 steps more would pass max_steps") as found:
        run.advance(2)
    assert (found.value.reason, found.value.step) == ("step-limit", LIMIT - 1)
    assert scene.iter == LIMIT - 1
    run.advance(1)
    assert scene.iter == LIMIT


@pytest.mark.req("EXP-11")
@pytest.mark.parametrize("steps", [0, -1])
def test_a_test_advances_by_a_step_or_more(steps: int) -> None:
    """YADE runs without end if it's asked for no steps."""
    scene, run, _ = made()
    with pytest.raises(ValueError, match="by 1 step or more"):
        run.advance(steps)
    assert scene.waited == []


@pytest.mark.req("EXP-11", "APP-9")
@pytest.mark.parametrize("value", [float("nan"), float("inf")])
def test_a_measure_that_isnt_finite_fails_the_run(value: float) -> None:
    """As values that blew up, and nothing is recorded of the row."""
    _, run, rows = made()
    run.advance(7)
    with pytest.raises(FailedError, match="force became") as found:
        run.record(deflection=0.0, force=value)
    assert (found.value.reason, found.value.step) == ("non-finite", 7)
    assert rows == []


@pytest.mark.req("APP-9")
@pytest.mark.parametrize(
    "measures",
    [{}, {"force": 1.0}, {"force": 1.0, "deflection": 0.0, "speed": 0.0}],
    ids=["none", "one missing", "one more"],
)
def test_a_row_holds_every_measure_and_no_other(measures: dict[str, float]) -> None:
    """Otherwise a column would be empty, or hold another's values."""
    _, run, rows = made()
    with pytest.raises(ValueError, match="a row holds deflection, force, and the test"):
        run.record(**measures)
    assert rows == []


@pytest.mark.req("EXP-11", "APP-9")
@pytest.mark.parametrize(
    ("body", "message"),
    [
        (
            "raise ValueError('the prism is too short')",
            "ValueError: the prism",
        ),
        ("run.record(strain=1.0)", "ValueError: a row holds"),
        ("settings['spam']", "KeyError: 'spam'"),
    ],
)
def test_whatever_a_script_raises_fails_the_run_and_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], body: str, message: str
) -> None:
    """With the step it got to, and the traceback in the log."""
    with pytest.raises(FailedError) as found:
        loaded(tmp_path, f"run.advance(3)\n{body}")
    assert (found.value.reason, found.value.step) == ("error", 3)
    assert str(found.value).startswith(f"loading.py failed: {message}")
    assert "Traceback" in capsys.readouterr().err


@pytest.mark.req("EXP-11")
def test_a_step_limit_reached_in_a_script_stays_one(tmp_path: Path) -> None:
    """It isn't an error of the script's."""
    with pytest.raises(FailedError) as found:
        loaded(tmp_path, f"run.advance({LIMIT + 1})")
    assert found.value.reason == "step-limit"


@pytest.mark.req("APP-9")
def test_a_plugin_is_read_from_its_file_each_time(tmp_path: Path) -> None:
    """Nothing of it stays in the process, or beside the file."""
    kept = SimpleNamespace(rows=[])
    for value in (1.0, 2.0):
        _, rows = loaded(tmp_path, f"run.record(force={value}, deflection=0.0)")
        kept.rows += rows
    assert [row[3] for row in kept.rows] == [1.0, 2.0]
    assert [path.name for path in tmp_path.iterdir()] == ["loading.py"]
