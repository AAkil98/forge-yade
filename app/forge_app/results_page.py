# SPDX-License-Identifier: MIT
"""A study's results: every curve, and each variation's mean and scatter below."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from forge_app.colours import LIGHT
from forge_app.curve import titled
from forge_app.curves import CurvesView, colour_of
from forge_app.results import LEFT_OUT
from forge_app.units import scattered, written

if TYPE_CHECKING:
    from PySide6.QtGui import QResizeEvent

    from forge_app.colours import Theme
    from forge_app.commands import Forge
    from forge_app.results import Results, Specimen, Variation

HINT = "Point at a curve to see whose it is, and click it to open its specimen."

KEY = QSize(18, 12)
"""The size of the line that shows a variation's colour, in points."""

NAMES = 2
"""The table's columns before the first result: the name, and what's done."""

NUMBERS = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter

MARGIN = 16
"""How far everything is from the page's left and right edges, in points."""

ROWS_SHOWN = 8
"""How many of the table's rows are shown at first, at most. The curves get the rest."""

WIDTH = 600
"""The dialog's width. Its height follows what it says."""


class ResultsPage(QWidget):
    """The page. It asks the window for whatever goes on elsewhere."""

    opened = Signal(str)
    """The specimen to open, by its simulation's ID."""

    start_wanted = Signal()
    """The study should be started again, for what's missing."""

    command_wanted = Signal()
    """What one would type to get the same should be shown (APP-1)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start without results."""
        super().__init__(parent)
        self._theme = LIGHT
        self._results: Results | None = None
        self._drawn: list[tuple[Variation, Specimen]] = []
        """Whose each curve is."""
        self._rows: list[QTreeWidgetItem] = []
        """The table's row for each variation."""
        self._divided = False
        """Whether the user has moved the line between the picture and the table."""
        self.title, self.about, self.under = QLabel(), QLabel(), QLabel()
        self.nothing = QLabel()
        for label in (self.title, self.about, self.under, self.nothing):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
        self.curves = CurvesView()
        self.curves.hovered.connect(self._hovered)
        self.curves.chosen.connect(lambda number: self._open(self._drawn[number][1]))
        self.table = QTreeWidget()
        self.table.setAccessibleName("Each variation's results")
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setUniformRowHeights(True)
        self.table.setIconSize(KEY)
        self.table.setMinimumHeight(90)
        self.table.itemSelectionChanged.connect(self._row_chosen)
        self.table.itemDoubleClicked.connect(lambda _item: self.open_chosen())
        self.table.setExpandsOnDoubleClick(False)
        self.table.itemExpanded.connect(lambda _item: self._make_room())
        self.start = QPushButton("Start the study…")
        self.start.clicked.connect(self.start_wanted)
        self.command = QPushButton("Show the command")
        self.command.clicked.connect(self.command_wanted)
        self._arrange()

    def _arrange(self) -> None:
        """Put everything in its place."""
        large = self.title.font()
        large.setPointSizeF(large.pointSizeF() * 1.4)
        large.setBold(True)
        self.title.setFont(large)
        picture = QWidget()
        column = QVBoxLayout(picture)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.curves, 1)
        column.addWidget(self.under)
        self.halves = QSplitter(Qt.Orientation.Vertical)
        self.halves.addWidget(picture)
        self.halves.addWidget(self.table)
        self.halves.setStretchFactor(0, 1)
        self.halves.setChildrenCollapsible(False)
        self.halves.splitterMoved.connect(self._divided_by_user)
        self.nothing.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bottom = QHBoxLayout()
        bottom.addStretch()
        bottom.addWidget(self.command)
        bottom.addWidget(self.start)
        page = QVBoxLayout(self)
        page.setContentsMargins(MARGIN, 12, MARGIN, 12)
        page.addWidget(self.title)
        page.addWidget(self.about)
        page.addWidget(self.halves, 1)
        page.addWidget(self.nothing, 1)
        page.addLayout(bottom)

    def show_results(self, results: Results, question: str) -> None:
        """Show a study's results, and the question that it asks."""
        self._results = results
        total, done = results.count(), results.count("done")
        self.title.setText(f"{results.study}: results")
        counted = f"{results.test}. {done} of {total} specimens done."
        if results.left_out():
            counted += f" Not in these results: {results.left_out()}."
        if any(variation.deviation for variation in results.variations):
            counted += " Each mean is given ± the standard deviation."
        self.about.setText(f"{question}\n{counted}")
        self.start.setVisible(done < total)
        self.halves.setVisible(done > 0)
        self.nothing.setVisible(done == 0)
        self.nothing.setText(_nothing(results))
        found = [
            (number, variation, specimen)
            for number, variation in enumerate(results.variations)
            for specimen in variation.specimens
            if specimen.curve is not None
        ]
        self._drawn = [(variation, specimen) for _, variation, specimen in found]
        self.curves.show_curves(
            [one.curve for _, _, one in found if one.curve is not None],
            [number for number, _, _ in found],
            len(results.variations),
        )
        self.under.setText(HINT)
        self._keep_room()
        self._fill(results)

    def _fill(self, results: Results) -> None:
        """List the variations, each with its specimens below it."""
        self.table.clear()
        titles = [titled(one.label, one.unit) for one in results.quantities]
        header = QTreeWidgetItem(["Variation", "Specimens", *titles])
        self.table.setHeaderItem(header)
        self._rows = []
        header.setToolTip(1, "How many are done, of those that the study asks for.")
        for column, quantity in enumerate(results.quantities, NAMES):
            header.setToolTip(
                column, f"{quantity.meaning}\n\nMean ± standard deviation."
            )
            header.setTextAlignment(column, NUMBERS)
        for variation in results.variations:
            row = QTreeWidgetItem(self.table, _of_variation(variation, results))
            row.setToolTip(0, f"{variation.label}\n\nIn forge: {variation.name}")
            self._rows.append(row)
            below = [
                QTreeWidgetItem(row, _of_specimen(specimen, results))
                for specimen in variation.specimens
            ]
            for item in (row, *below):
                for column in range(NAMES, self.table.columnCount()):
                    item.setTextAlignment(column, NUMBERS)
            # With one variation there's nothing to compare but its specimens.
            row.setExpanded(len(results.variations) == 1)
        columns = self.table.header()
        columns.setStretchLastSection(False)
        columns.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        columns.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self._draw_keys()
        self._divided = False
        # What was just shown or hidden changes the room that there is.
        page = self.layout()
        if page is not None:
            page.activate()
        self.halves.setSizes([self.halves.height(), 0])
        self._make_room()

    def _keep_room(self) -> None:
        """Keep room below the curves for the longest text that can come there.

        Else the picture would shrink, and move away from the mouse that points at it.
        """
        shown = self.under.text()
        longest = max((self._about(*one) for one in self._drawn), key=len, default=HINT)
        self.under.setText(longest)
        width = self.width() - 2 * MARGIN
        self.under.setMinimumHeight(self.under.heightForWidth(width))
        self.under.setText(shown)

    def _make_room(self) -> None:
        """Have the table show its rows, up to a number, unless it does already.

        Once the user has chosen its height, it stays.
        """
        if self._divided or not self._rows:
            return
        rows = sum(
            1 + (row.childCount() if row.isExpanded() else 0) for row in self._rows
        )
        height = self.table.sizeHintForRow(0) * min(rows, ROWS_SHOWN)
        height += self.table.header().sizeHint().height()
        height += 2 * self.table.frameWidth()
        above, below = self.halves.sizes()
        if below < height:
            self.halves.setSizes([max(1, above + below - height), height])

    def _divided_by_user(self) -> None:
        """Leave the picture's and the table's heights to the user from now on."""
        self._divided = True

    def _draw_keys(self) -> None:
        """Give each variation the colour of its curves."""
        for number, row in enumerate(self._rows):
            colour = colour_of(number, len(self._rows), self._theme)
            if colour is not None:
                row.setIcon(0, _key(colour))

    def set_theme(self, theme: Theme) -> None:
        """Take the window's colours."""
        self._theme = theme
        self.curves.set_theme(theme)
        self._draw_keys()

    # What the user points at and chooses.

    def _hovered(self, number: int) -> None:
        """Say whose curve is under the mouse, and what it came to."""
        self.under.setText(HINT if number < 0 else self._about(*self._drawn[number]))

    def _about(self, variation: Variation, specimen: Specimen) -> str:
        """Return which specimen it is, and what the test found out about it."""
        values = specimen.values or {}
        quantities = self._results.quantities if self._results is not None else ()
        found = [f"{q.label}: {written(values[q.name], q.unit)}" for q in quantities]
        return "    ".join([f"{variation.label}, specimen {specimen.number}", *found])

    # What Qt calls, by the name that it gives it.

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt's name
        """Keep room for the longest text at the new width."""
        super().resizeEvent(event)
        self._keep_room()

    def _chosen(self) -> tuple[Variation, Specimen | None] | None:
        """Return the variation that's chosen in the table, or one of its specimens."""
        items = self.table.selectedItems()
        if not items or self._results is None:
            return None
        above = items[0].parent()
        row = self.table.indexOfTopLevelItem(above or items[0])
        variation = self._results.variations[row]
        if above is None:
            return variation, None
        return variation, variation.specimens[above.indexOfChild(items[0])]

    def _row_chosen(self) -> None:
        """Bring the curves of what's chosen to the front."""
        chosen = self._chosen()
        if chosen is None:
            self.curves.pick(None)
            return
        self.curves.pick(
            [
                number
                for number, (variation, specimen) in enumerate(self._drawn)
                if variation is chosen[0]
                and (chosen[1] is None or specimen is chosen[1])
            ]
        )

    def show_all_alike(self) -> None:
        """Leave no variation in front of the others."""
        self.table.clearSelection()

    def open_chosen(self) -> None:
        """Open the specimen that's chosen, or a variation's list of them."""
        chosen = self._chosen()
        if chosen is None:
            return
        if chosen[1] is None:
            item = self.table.selectedItems()[0]
            item.setExpanded(not item.isExpanded())
            return
        self._open(chosen[1])

    def _open(self, specimen: Specimen) -> None:
        """Ask for a specimen that has been tested."""
        if specimen.values is None:
            self.under.setText(f"This specimen is {LEFT_OUT[specimen.state]}.")
            return
        self.opened.emit(specimen.id)


class ChooseResults(QDialog):
    """Which study's results to show."""

    def __init__(self, forge: Forge, parent: QWidget | None = None) -> None:
        """List the studies."""
        super().__init__(parent)
        self.setWindowTitle("Open a study's results")
        self.setFixedWidth(WIDTH)
        self._forge = forge
        self._studies = forge.studies()
        self.study = QComboBox()
        self.study.addItems([study.name for study in self._studies])
        self.study.currentIndexChanged.connect(self._describe)
        self.question, self.command = QLabel(), QLabel()
        for label in (self.question, self.command):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
        self.command.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.show_them = buttons.addButton(
            "Open", QDialogButtonBox.ButtonRole.AcceptRole
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        choice = QHBoxLayout()
        label = QLabel("&Study")
        label.setBuddy(self.study)
        choice.addWidget(label)
        choice.addWidget(self.study)
        choice.addStretch()
        column = QVBoxLayout(self)
        column.setSpacing(12)
        column.addLayout(choice)
        column.addWidget(self.question)
        column.addWidget(QLabel("The same in a terminal:"))
        column.addWidget(self.command)
        column.addStretch()
        column.addWidget(buttons)
        self._describe()

    def _describe(self) -> None:
        """Say what the chosen study asks, and the command that will run."""
        self.show_them.setEnabled(bool(self._studies))
        if self._studies:
            chosen = self._studies[self.study.currentIndex()]
            self.question.setText(chosen.question)
            self.command.setText(self._forge.typed(*arguments(chosen.name)))
        else:
            self.question.setText(f"There's no study in {self._forge.folder}/studies.")
        self.adjustSize()


def arguments(study: str) -> tuple[str, ...]:
    """Return what forge is started with, to get a study's results."""
    return ("results", study, "--json")


def _nothing(results: Results) -> str:
    """Say why there's nothing to show, and what to do."""
    said = "No specimen of this study is done, so there are no results yet."
    stale = results.count("stale")
    if stale:
        said = (
            f"An earlier version of forge made {stale} of this study's"
            f" {results.count()} specimens. They aren't wrong, but these results"
            " leave them out. Start the study to run them again."
        )
    return said


def _of_variation(variation: Variation, results: Results) -> list[str]:
    """Return a variation's row of the table."""
    done, total = variation.done, len(variation.specimens)
    row = [variation.label, f"{done}" if done == total else f"{done} of {total}"]
    for one in results.quantities:
        if variation.mean is None:
            row.append("none")
            continue
        apart = variation.deviation
        row.append(
            scattered(variation.mean[one.name], apart[one.name] if apart else None)
        )
    return row


def _of_specimen(specimen: Specimen, results: Results) -> list[str]:
    """Return a specimen's row of the table."""
    row = [f"Specimen {specimen.number}", LEFT_OUT.get(specimen.state, "done")]
    if specimen.values is not None:
        row += [written(specimen.values[one.name]) for one in results.quantities]
    return row


def _key(colour: str) -> QIcon:
    """Return a short line of a colour, as sharp as the screen allows."""
    scale = 2
    picture = QPixmap(KEY * scale)
    picture.setDevicePixelRatio(scale)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(colour))
    painter.drawRoundedRect(QRectF(0, KEY.height() / 2 - 2, KEY.width(), 4), 2, 2)
    painter.end()
    # The same when its row is chosen, or it would no longer match the curves.
    key = QIcon(picture)
    key.addPixmap(picture, QIcon.Mode.Selected)
    return key
