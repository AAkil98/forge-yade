# SPDX-License-Identifier: MIT
"""Start the app: `python -m forge_app [a simulation's folder]`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from forge_app.commands import Forge
from forge_app.specimen import surface_format
from forge_app.window import Window

FORGE = Forge(Path(__file__).resolve().parents[2])
"""forge itself, beside the app in the repo."""


def main() -> int:
    """Open the window, and the simulation if one is named."""
    parser = argparse.ArgumentParser(prog="forge_app", description=__doc__)
    parser.add_argument("run", nargs="?", type=Path, help="a simulation's folder")
    asked = parser.parse_args()
    QSurfaceFormat.setDefaultFormat(surface_format())
    app = QApplication(sys.argv[:1])
    app.setApplicationName("forge")
    window = Window(FORGE)
    window.show()
    if asked.run is not None:
        # Once the window is there, so that a message has something to be over.
        QTimer.singleShot(0, lambda: window.open(asked.run))
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
