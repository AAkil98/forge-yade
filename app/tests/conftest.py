# SPDX-License-Identifier: MIT
"""What the app's tests share: a run in forge's own format, to open."""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pytest
from forge_app.commands import Forge
from forge_app.specimen import surface_format
from PySide6.QtGui import QAction, QSurfaceFormat
from PySide6.QtWidgets import QMainWindow, QMenu, QMessageBox

REPO = Path(__file__).resolve().parents[2]
ANSWERS = REPO / "tests" / "examples"
EXAMPLES = ANSWERS / "run-directory" / "1"
"""Files that forge's own tests check against its schemas and its code, so the
app's tests can't drift from what forge writes (the interface's spec, §5.1)."""

# Qt takes it only before it starts.
QSurfaceFormat.setDefaultFormat(surface_format())


@pytest.fixture(autouse=True)
def _no_message_waits(monkeypatch: pytest.MonkeyPatch) -> None:
    """Fail on a message that the test doesn't expect: nobody is there to close it."""

    def said(box: QMessageBox) -> int:
        pytest.fail(f"the app said: {box.text()} {box.informativeText()}")

    monkeypatch.setattr(QMessageBox, "exec", said)


def in_menus(window: QMainWindow) -> list[QAction]:
    """Return every action, wherever it is in the menus."""

    def of(menu: QMenu) -> list[QAction]:
        found = []
        for action in menu.actions():
            inner = action.menu()
            if isinstance(inner, QMenu):
                found += of(inner)
            elif not action.isSeparator():
                found.append(action)
        return found

    menus = [bar.menu() for bar in window.menuBar().actions()]
    return [found for menu in menus if isinstance(menu, QMenu) for found in of(menu)]


@pytest.fixture
def tests() -> Path:
    """Return the folder of forge's own kinds of test."""
    return REPO / "catalog" / "tests"


@pytest.fixture
def forge() -> Forge:
    """Return forge itself, which these tests must not start."""
    return Forge(REPO)


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """Return a finished run's folder, to look at or to damage."""
    folder = tmp_path / "d3b223d26050"
    shutil.copytree(EXAMPLES / "complete-run", folder)
    shutil.copytree(EXAMPLES / "snapshots", folder / "snapshots")
    return folder


@dataclass(frozen=True)
class Live:
    """A run that goes on as the test says, in the order that forge writes."""

    folder: Path
    provenance: bytes

    def snapshot(self, step: int, *, like: int = 0) -> None:
        """Save one, which looks like one of the example's."""
        source = EXAMPLES / "snapshots" / f"{like:09d}.vtp"
        shutil.copy(source, self.folder / "snapshots" / f"{step:09d}.vtp")

    def thin_out(self, *steps: int) -> None:
        """Delete some, as forge does to make room."""
        for step in steps:
            (self.folder / "snapshots" / f"{step:09d}.vtp").unlink()

    def write(self, text: str) -> None:
        """Add to the curve's file, a whole row or a part of one."""
        with (self.folder / "series.csv").open("a", encoding="utf-8") as file:
            file.write(text)

    def go_on(self, step: int, *, like: int = 0) -> None:
        """Load it further: one more row, and one more snapshot."""
        self.write(f"{step},{step * 1e-7},{step * -1e-8},{step * -4000.0}\n")
        self.snapshot(step, like=like)

    def let_go(self) -> None:
        """Give up the claim, as forge does last."""
        shutil.rmtree(self.folder / ".claim", ignore_errors=True)

    def finish(self) -> None:
        """End it well."""
        (self.folder / "provenance.json").write_bytes(self.provenance)
        self.let_go()

    def fail(self) -> None:
        """End it badly."""
        shutil.copy(EXAMPLES / "failed-run" / "failure.json", self.folder)
        self.let_go()


@pytest.fixture
def live(run: Path) -> Live:
    """Return a run that forge has just begun: one row, and one snapshot."""
    found = Live(run, (run / "provenance.json").read_bytes())
    for name in ("provenance.json", "outcome.json"):
        (run / name).unlink()
    found.thin_out(100, 200)
    header, first, *_ = (run / "series.csv").read_text("utf-8").splitlines()
    (run / "series.csv").write_text(f"{header}\n{first}\n", encoding="utf-8")
    (run / ".claim").mkdir()
    (run / ".claim" / "heartbeat").touch()
    return found


STUDY = "m1-regression"
"""The study whose answers the examples hold."""


def results_example(name: str) -> str:
    """Return what a real forge answered to `forge results --json`."""
    return (ANSWERS / "study-results" / "1" / f"{name}.json").read_text("utf-8")


def make_curves(answer: str, runs: Path) -> None:
    """Make a folder for each simulation that an answer has results of.

    Each has the example's files, and a curve of its own: three points, up and down
    again, higher for each one that follows.
    """
    done = [
        run["run_id"]
        for variation in json.loads(answer)["variations"]
        for run in variation["runs"]
        if run["state"] == "done"
    ]
    for number, name in enumerate(done, 1):
        folder = runs / name
        shutil.copytree(EXAMPLES / "complete-run", folder)
        shutil.copytree(EXAMPLES / "snapshots", folder / "snapshots")
        rows = [(0, 0.0, 0.0), (100, -0.005, -1e6 * number), (200, -0.01, -5e5)]
        lines = [f"{step},{step * 1e-7},{x},{y}\n" for step, x, y in rows]
        header = "step,time,axial_strain,axial_stress\n"
        (folder / "series.csv").write_text(header + "".join(lines), encoding="utf-8")


@dataclass(frozen=True)
class StandIn:
    """A folder with a stand-in for forge, which does what the test says."""

    folder: Path
    told: Path
    runs: Path

    @property
    def forge(self) -> Forge:
        """What the app takes for forge."""
        program = Path(__file__).with_name("stand_in.py")
        return Forge(self.folder, (sys.executable, str(program), str(self.told)))

    def plans(self, name: str) -> None:
        """Have it answer `forge plan` with one of the examples."""
        (self.told / "refusal.txt").unlink(missing_ok=True)
        shutil.copy(ANSWERS / "plan" / "1" / f"{name}.json", self.told / "plan.json")

    def finds(self, name: str) -> None:
        """Have it answer `forge results` with one of the examples."""
        answer = results_example(name)
        (self.told / "results.json").write_text(answer, encoding="utf-8")
        make_curves(answer, self.runs)

    def finds_again(self) -> None:
        """Have it answer once more, after it refused."""
        (self.told / "refusal.txt").unlink()

    def holds_back(self) -> Path:
        """Have it wait before it gives results, until the file returned is gone."""
        (self.told / "hold").touch()
        return self.told / "hold"

    def refuses(self, why: str) -> None:
        """Have it fail to plan, and to give results."""
        (self.told / "refusal.txt").write_text(why, encoding="utf-8")

    def tells(self, name: str) -> None:
        """Have it go through the events of one of the examples."""
        source = ANSWERS / "run-events" / "1" / f"{name}.jsonl"
        shutil.copy(source, self.told / "events.jsonl")

    def go_on(self, lines: int = 1) -> None:
        """Let it print that many more events."""
        with (self.told / "go").open("ab") as file:
            file.write(b"." * lines)

    def dies(self, why: str) -> None:
        """Have it end before the study does."""
        (self.told / "die.txt").write_text(why, encoding="utf-8")

    def asked(self) -> list[dict[str, Any]]:
        """Return what it was started with, each time."""
        path = self.told / "asked.jsonl"
        lines = path.read_text("utf-8").splitlines() if path.exists() else []
        return [json.loads(line) for line in lines]

    def run(self, number: int) -> Path:
        """Return the folder of one of the plan's runs."""
        plan = json.loads((self.told / "plan.json").read_text("utf-8"))
        return self.runs / str(plan["runs"][number]["run_id"])

    def holds(self, live: Live, number: int) -> Live:
        """Make a running simulation one of the plan's."""
        self.runs.mkdir(parents=True, exist_ok=True)
        shutil.move(live.folder, self.run(number))
        return replace(live, folder=self.run(number))


@pytest.fixture
def stand_in(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> StandIn:
    """Return a stand-in with two studies, neither of which was ever run."""
    folder, told, store = (tmp_path / name for name in ("my forge", "told", "store"))
    for path in (folder, told):
        path.mkdir()
    for study in ("benchmark", STUDY):
        shutil.copytree(REPO / "studies" / study, folder / "studies" / study)
    shutil.copytree(REPO / "catalog" / "tests", folder / "catalog" / "tests")
    settings = f"# where they are kept\nFORGE_DATA_STORE={store}\n"
    (folder / "forge.local.env").write_text(settings, encoding="utf-8")
    (told / "go").touch()
    # What the app leaves behind for a study that goes on without it.
    monkeypatch.setattr(tempfile, "tempdir", str(told))
    monkeypatch.setenv("TMPDIR", str(told))
    made = StandIn(folder, told, store / "runs")
    made.plans("new")
    made.tells("some-fail")
    return made
