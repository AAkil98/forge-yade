# SPDX-License-Identifier: MIT
"""What the app's tests share: a run in forge's own format, to open."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest
from forge_app.specimen import surface_format
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QMessageBox

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "tests" / "examples" / "run-directory" / "1"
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


@pytest.fixture
def tests() -> Path:
    """Return the folder of forge's own kinds of test."""
    return REPO / "catalog" / "tests"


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
