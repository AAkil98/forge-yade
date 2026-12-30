# SPDX-License-Identifier: MIT
"""Every specimen's curve in one picture, coloured by the study's variation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import QPointF, Qt, Signal

from forge_app.colours import LIGHT
from forge_app.curve import colour_axes, still, titled

if TYPE_CHECKING:
    from collections.abc import Collection, Sequence

    import numpy.typing as npt
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QWidget

    from forge_app.colours import Theme
    from forge_app.runs import Curve

    Floats = npt.NDArray[np.float64]

FEW = 24
"""Up to how many curves are drawn with a thicker line. On the Mac, 312 took 0.7 s
that way, and 0.05 s with a thin one."""

THICK, THIN = 2, 1

REACH = 12.0
"""How far from a curve the mouse can be and still mean it, in points."""

BEHIND, IN_FRONT, UNDER_MOUSE = 0, 1, 2
"""What's drawn over what."""

Look = tuple[str, int, int]
"""A curve's colour, its thickness and its place among those."""


def colour_of(variation: int, variations: int, theme: Theme) -> str | None:
    """Return the colour that tells a variation from the others, if there are enough."""
    return theme.series[variation] if variations <= len(theme.series) else None


class CurvesView(pg.PlotWidget):  # type: ignore[misc]  # pyqtgraph has no type information
    """The curves. A click chooses the nearest."""

    chosen = Signal(int)
    """The number of the curve that was clicked."""

    hovered = Signal(int)
    """The number of the curve that's under the mouse, or -1 for none."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start without a curve."""
        super().__init__(parent)
        self.setMinimumSize(300, 160)
        self.setAccessibleName("The curve of every specimen")
        still(self)
        self.setMouseTracking(True)
        self._theme = LIGHT
        self._lines: list[pg.PlotDataItem] = []
        self._looks: list[Look | None] = []
        self._variations: list[int] = []
        self._several = 1
        self._picked: Collection[int] | None = None
        self._under = -1
        self._x: Floats = np.empty(0)
        self._y: Floats = np.empty(0)
        self._of: npt.NDArray[np.int64] = np.empty(0, dtype=np.int64)
        self._next: npt.NDArray[np.int64] = np.empty(0, dtype=np.int64)

    def show_curves(
        self, curves: Sequence[Curve], of: Sequence[int], variations: int
    ) -> None:
        """Draw curves, each `of` one of so many variations."""
        plot = self.getPlotItem()
        plot.clear()
        self._lines = [
            plot.plot(c.x.values, c.y.values, antialias=True) for c in curves
        ]
        self._looks = [None] * len(curves)
        self._variations, self._several = list(of), variations
        self._picked, self._under = None, -1
        # Every row of every curve, to find the nearest, and the row that follows it.
        rows = np.array([len(curve.x.values) for curve in curves], dtype=np.int64)
        self._of = np.repeat(np.arange(len(curves)), rows)
        self._x = np.concatenate([np.empty(0), *(curve.x.values for curve in curves)])
        self._y = np.concatenate([np.empty(0), *(curve.y.values for curve in curves)])
        self._next = np.arange(len(self._x)) + 1
        self._next[np.cumsum(rows) - 1] -= 1
        if curves:
            plot.setLabel("bottom", titled(curves[0].x.label, curves[0].x.unit))
            plot.setLabel("left", titled(curves[0].y.label, curves[0].y.unit))
        plot.autoRange(padding=0.04)
        self._draw()

    def pick(self, curves: Collection[int] | None) -> None:
        """Bring some curves to the front and leave the others grey; None for all."""
        self._picked = curves
        self._draw()

    def set_theme(self, theme: Theme) -> None:
        """Take the window's colours."""
        self._theme = theme
        colour_axes(self, theme)
        self._draw()

    def _draw(self) -> None:
        """Give each curve its colour, its thickness and its place.

        Only those that change. With 300 curves, drawing them all again took 0.4 s,
        each time that the mouse went from one to the next.
        """
        for number, line in enumerate(self._lines):
            look = self._look_of(number)
            if self._looks[number] != look:
                self._looks[number] = look
                colour, width, place = look
                line.setPen(pg.mkPen(colour, width=width))
                line.setZValue(place)

    def _look_of(self, number: int) -> Look:
        """Return how a curve is to be drawn."""
        coloured = len(self._lines) if self._picked is None else len(self._picked)
        width = THICK if coloured <= FEW else THIN
        own = colour_of(self._variations[number], self._several, self._theme)
        if number == self._under:
            return self._theme.ink, THICK, UNDER_MOUSE
        if self._picked is None:
            return own or self._theme.second_ink, width, BEHIND
        if number in self._picked:
            return own or self._theme.line, width, IN_FRONT
        return self._theme.axis, THIN, BEHIND

    def nearest(self, place: QPointF) -> int:
        """Return the curve within reach of a place in the picture, or -1 for none."""
        box = self.getPlotItem().getViewBox()
        if not len(self._x) or not box.sceneBoundingRect().contains(place):
            return -1
        # In points on the screen, from the place: that's how near it looks.
        origin = box.mapViewToScene(QPointF(0, 0))
        one = box.mapViewToScene(QPointF(1, 1))
        x = self._x * (one.x() - origin.x()) + origin.x() - place.x()
        y = self._y * (one.y() - origin.y()) + origin.y() - place.y()
        # To the line from each row to the next, not only to the row.
        along_x, along_y = x[self._next] - x, y[self._next] - y
        length = along_x**2 + along_y**2
        share = np.zeros_like(length)
        np.divide(-(x * along_x + y * along_y), length, out=share, where=length > 0)
        share = share.clip(0, 1)
        away = (x + share * along_x) ** 2 + (y + share * along_y) ** 2
        found = int(away.argmin())
        return int(self._of[found]) if away[found] <= REACH**2 else -1

    # What Qt calls, by the names that it gives them.

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Say which curve is under the mouse."""
        super().mouseMoveEvent(event)
        self._hover(self.nearest(self.mapToScene(event.position().toPoint())))

    def leaveEvent(self, event: object) -> None:  # noqa: N802 - Qt's name
        """Say that none is."""
        super().leaveEvent(event)
        self._hover(-1)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Choose the curve under the mouse."""
        found = self.nearest(self.mapToScene(event.position().toPoint()))
        if event.button() == Qt.MouseButton.LeftButton and found >= 0:
            self.chosen.emit(found)

    def _hover(self, number: int) -> None:
        """Draw a curve over the others, and say which it is."""
        if number != self._under:
            self._under = number
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if number >= 0
                else Qt.CursorShape.ArrowCursor
            )
            self._draw()
            self.hovered.emit(number)
