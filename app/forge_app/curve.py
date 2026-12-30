# SPDX-License-Identifier: MIT
"""The test's curve, up to what the specimen shows, and what's still to come."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPointF, Qt, Signal

if TYPE_CHECKING:
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QWidget

    from forge_app.colours import Theme
    from forge_app.runs import Run


class CurveView(pg.PlotWidget):  # type: ignore[misc]  # pyqtgraph has no type information
    """The curve, with a dot where the specimen is. A click goes there."""

    chosen = Signal(int)
    """The row of the curve that was clicked."""

    hovered = Signal(int)
    """The row of the curve that's under the mouse, or -1 for none."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start without a curve."""
        super().__init__(parent)
        self.setMinimumSize(300, 240)
        self.setAccessibleName("The test's curve")
        plot = still(self)
        self._whole = plot.plot(antialias=True)
        self._past = plot.plot(antialias=True)
        self._under_mouse = pg.InfiniteLine(angle=90, movable=False)
        self._under_mouse.setVisible(False)
        plot.addItem(self._under_mouse, ignoreBounds=True)
        self._dot = pg.ScatterPlotItem(size=12, antialias=True)
        plot.addItem(self._dot)
        self.setMouseTracking(True)
        self._run: Run | None = None

    def show_run(self, run: Run, row: int) -> None:
        """Draw a run's curve, with the specimen at one of its rows."""
        self._run = run
        self._whole.setData(run.x.values, run.y.values)
        plot = self.getPlotItem()
        plot.setLabel("bottom", titled(run.x.label, run.x.unit))
        plot.setLabel("left", titled(run.y.label, run.y.unit))
        plot.autoRange(padding=0.04)
        self.go_to(row)

    def go_to(self, row: int) -> None:
        """Bring the curve to where the specimen is."""
        if self._run is None:
            return
        x, y = self._run.x.values, self._run.y.values
        self._past.setData(x[: row + 1], y[: row + 1])
        self._dot.setData(x[row : row + 1], y[row : row + 1])

    def set_theme(self, theme: Theme) -> None:
        """Take the window's colours."""
        colour_axes(self, theme)
        self._whole.setPen(pg.mkPen(theme.faint_line, width=2))
        self._past.setPen(pg.mkPen(theme.line, width=2))
        self._dot.setBrush(pg.mkBrush(theme.line))
        self._dot.setPen(pg.mkPen(theme.surface, width=2))
        self._under_mouse.setPen(pg.mkPen(theme.axis, width=1))

    def row_at(self, place: QPointF) -> int:
        """Return the row whose place along the x axis is nearest, or -1 for none."""
        box = self.getPlotItem().getViewBox()
        if self._run is None or not box.sceneBoundingRect().contains(place):
            return -1
        x = box.mapSceneToView(place).x()
        return int(np.abs(self._run.x.values - x).argmin())

    # What Qt calls, by the names that it gives them.

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Say which row is under the mouse."""
        super().mouseMoveEvent(event)
        self._hover(self.row_at(self.mapToScene(event.position().toPoint())))

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Say that none is."""
        super().leaveEvent(event)
        self._hover(-1)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Choose the row under the mouse."""
        row = self.row_at(self.mapToScene(event.position().toPoint()))
        if event.button() == Qt.MouseButton.LeftButton and row >= 0:
            self.chosen.emit(row)

    def _hover(self, row: int) -> None:
        """Mark a row's place, and say which it is."""
        self._under_mouse.setVisible(row >= 0)
        if self._run is not None and row >= 0:
            self._under_mouse.setPos(self._run.x.values[row])
        self.hovered.emit(row)


def still(widget: pg.PlotWidget) -> pg.PlotItem:
    """Have a plot stay as it is under the mouse, and return what it draws on."""
    plot = widget.getPlotItem()
    plot.setMenuEnabled(False)
    plot.hideButtons()
    plot.setMouseEnabled(x=False, y=False)
    plot.showGrid(x=True, y=True, alpha=0.25)
    for side in ("left", "bottom"):
        plot.getAxis(side).enableAutoSIPrefix(enable=False)
    return plot


def colour_axes(widget: pg.PlotWidget, theme: Theme) -> None:
    """Give a plot's background and axes the window's colours."""
    widget.setBackground(theme.surface)
    for side in ("left", "bottom"):
        axis = widget.getPlotItem().getAxis(side)
        axis.setPen(pg.mkPen(theme.axis))
        axis.setTextPen(pg.mkPen(theme.second_ink))


def titled(label: str, unit: str) -> str:
    """Return a title with its unit, if it has one."""
    return label if unit == "1" else f"{label} ({unit})"
