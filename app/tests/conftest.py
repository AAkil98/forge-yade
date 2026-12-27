# SPDX-License-Identifier: MIT
"""What the app's tests share: a run in forge's own format, to open."""

from __future__ import annotations

import shutil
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
