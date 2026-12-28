# SPDX-License-Identifier: MIT
"""The colour scale under the specimen: what each colour means, in numbers."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from forge_app.snapshots import DAMAGE

if TYPE_CHECKING:
    from forge_app.snapshots import Colouring

BAR = 10
"""The height of the bar, in points."""


class Scale(QWidget):
    """A bar of the scale's colours, with a number at each end and in the middle."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start with the scale of the damage."""
        super().__init__(parent)
        self._colouring = DAMAGE
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def show_colouring(self, colouring: Colouring) -> None:
        """Take another scale."""
        self._colouring = colouring
        self.setAccessibleName(f"{colouring.title}. {', '.join(colouring.marks)}")
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the room for the bar, its title and its numbers."""
        return QSize(320, BAR + 2 * self.fontMetrics().height() + 10)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt's name
        """Return the same height, whatever the width."""
        return QSize(200, self.sizeHint().height())

    def paintEvent(self, _event: QPaintEvent) -> None:  # noqa: N802 - Qt's name
        """Draw the title, the bar, then the numbers."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        line = self.fontMetrics().height()
        painter.setPen(self.palette().windowText().color())
        whole = QRectF(0, 0, self.width(), line)
        painter.drawText(whole, Qt.AlignmentFlag.AlignLeft, self._colouring.title)
        colours = QLinearGradient(0, 0, self.width(), 0)
        ramp = self._colouring.ramp
        for index, colour in enumerate(ramp):
            colours.setColorAt(index / (len(ramp) - 1), QColor(colour))
        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(colours)
        painter.drawRoundedRect(QRectF(0, line + 4, self.width(), BAR), 3, 3)
        painter.restore()
        numbers = QRectF(0, line + BAR + 8, self.width(), line)
        for text, where in zip(
            self._colouring.marks,
            (
                Qt.AlignmentFlag.AlignLeft,
                Qt.AlignmentFlag.AlignHCenter,
                Qt.AlignmentFlag.AlignRight,
            ),
            strict=True,
        ):
            painter.drawText(numbers, where, text)
