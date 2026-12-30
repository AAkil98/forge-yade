# SPDX-License-Identifier: MIT
"""Asking which study to start, and saying first how long it should take (APP-14)."""

from __future__ import annotations

import os
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from forge_app.errors import CantOpenError
from forge_app.progress import Plan, needed

if TYPE_CHECKING:
    from forge_app.commands import Command, Forge

LOOK_TIME = 100
"""How often it looks whether forge has answered, in ms."""

WIDTH = 600
"""The dialog's width. Its height follows what it says."""

SPARED = 2
"""The cores that are left free, unless the user says otherwise (APP-32)."""


def usual_at_once(cores: int) -> int:
    """Return how many simulations to run at once on a computer (APP-32)."""
    return max(1, cores - SPARED)


class StartStudy(QDialog):
    """Which study to start, how much of it, and how many simulations at once."""

    def __init__(
        self, forge: Forge, parent: QWidget | None = None, study: str | None = None
    ) -> None:
        """List the studies, and look at the first, or at the one that's named."""
        super().__init__(parent)
        self.setWindowTitle("Start a study")
        self.setFixedWidth(WIDTH)
        self._forge = forge
        self._studies = forge.studies()
        self._command: Command | None = None
        self.plan: Plan | None = None
        """What forge says of the study, once it has answered."""
        self._timer = QTimer(self, interval=LOOK_TIME)
        self._timer.timeout.connect(self._answered)
        self._make_widgets()
        self.finished.connect(self._leave)
        if study is not None:
            self.study.setCurrentText(study)
        self.look()

    def _make_widgets(self) -> None:
        """Make what it shows."""
        self.study = QComboBox()
        self.study.addItems([study.name for study in self._studies])
        # Also when the same one is chosen again, to look once more.
        self.study.activated.connect(self.look)
        cores = os.cpu_count() or 1
        self.at_once = QSpinBox()
        self.at_once.setRange(1, cores)
        self.at_once.setValue(usual_at_once(cores))
        self.at_once.setToolTip(f"This computer has {cores} cores.")
        self.at_once.valueChanged.connect(self._describe)
        self.question, self.says, self.command = QLabel(), QLabel(), QLabel()
        for label in (self.question, self.says, self.command):
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setWordWrap(True)
        self.command.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        self.failed, self.stale = QCheckBox(), QCheckBox()
        for box in (self.failed, self.stale):
            box.toggled.connect(self._describe)
        self.buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.start = self.buttons.addButton(
            "Start", QDialogButtonBox.ButtonRole.AcceptRole
        )
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        choices = QGridLayout()
        for row, (text, choice) in enumerate(
            (("&Study", self.study), ("Simulations at &once", self.at_once))
        ):
            label = QLabel(text)
            label.setBuddy(choice)
            choices.addWidget(label, row, 0)
            choices.addWidget(choice, row, 1, Qt.AlignmentFlag.AlignLeft)
        choices.setColumnStretch(1, 1)
        column = QVBoxLayout(self)
        column.setSpacing(12)
        column.addLayout(choices)
        for part in (self.question, self.failed, self.stale, self.says):
            column.addWidget(part)
        column.addWidget(QLabel("The same in a terminal:"))
        column.addWidget(self.command)
        column.addStretch()
        column.addWidget(self.buttons)

    def look(self) -> None:
        """Ask forge what the chosen study still needs."""
        self._leave()
        self.plan = None
        for box in (self.failed, self.stale):
            box.setChecked(False)
            box.hide()
        self.start.setEnabled(False)
        if not self._studies:
            self.says.setText(f"There's no study in {self._forge.folder / 'studies'}.")
            return
        chosen = self._studies[self.study.currentIndex()]
        self.question.setText(chosen.question)
        self.says.setText("Looking at what's done already…")
        self.command.setText(self._forge.typed(*self.arguments()))
        self.adjustSize()
        try:
            self._command = self._forge.start("plan", chosen.name, "--json")
        except CantOpenError as error:
            self._refuse(error)
            return
        self._timer.start()

    def _answered(self) -> None:
        """Take in forge's answer once it's there."""
        code = None if self._command is None else self._command.ended()
        if self._command is None or code is None:
            return
        if code:
            self._refuse(
                CantOpenError(
                    what=self._command.problem(),
                    means="Nothing was started, and no file is affected.",
                    then="If it's Docker that isn't running, start it. Then choose"
                    " the study again.",
                )
            )
        else:
            try:
                self.plan = Plan(self._command.output())
            except CantOpenError as error:
                self._refuse(error)
        self._leave()
        self._describe()

    def _refuse(self, error: CantOpenError) -> None:
        """Say in the dialog why the study can't be started (APP-13)."""
        self.says.setText(f"{error.what}\n\n{error.means}\n\n{error.then}")
        self.adjustSize()

    def _leave(self) -> None:
        """Stop asking forge."""
        self._timer.stop()
        if self._command is not None:
            self._command.stop()
            self._command.forget()
            self._command = None

    def _describe(self) -> None:
        """Say what would be launched, and how long it should take."""
        self.command.setText(self._forge.typed(*self.arguments()))
        if self.plan is not None:
            self.says.setText(self._described(self.plan))
        self.adjustSize()

    def _described(self, plan: Plan) -> str:
        """Offer what a plan leaves to choose, and return what it comes to."""
        failed, stale = plan.count("failed"), plan.count("stale")
        self.failed.setText(f"Try again what failed: {failed}")
        self.failed.setVisible(failed > 0)
        self.stale.setText(f"Run again what an earlier version of forge made: {stale}")
        self.stale.setVisible(stale > 0)
        packings, runs = plan.chosen(
            failed=self.failed.isChecked(), stale=self.stale.isChecked()
        )
        self.start.setEnabled(bool(runs))
        total, done = len(plan.runs), plan.count("done")
        if not runs:
            said = f"Nothing to run: {done} of {total} simulations are done."
            if stale:
                said += (
                    f" An earlier version of forge made {stale}. They aren't wrong,"
                    " and are run again only if you ask."
                )
            return said
        said = f"Simulations to run: {len(runs)} of {total}."
        if packings:
            said += (
                f" First, their spheres are packed. Packings to make: {len(packings)}."
            )
        time = needed(plan, packings, runs, self.at_once.value())
        said += f"\n\nThis should take {time}"
        said += (
            ". That's a rough guess from the study's own file: none of its"
            " simulations has finished on this computer yet."
            if time.guess
            else ", going by how long this study's took on this computer."
        )
        return said

    def arguments(self) -> tuple[str, ...]:
        """Return what forge is started with."""
        return (
            "run",
            self.study.currentText(),
            *("--jobs", str(self.at_once.value())),
            *(("--retry-failed",) if self.failed.isChecked() else ()),
            *(("--rerun-stale",) if self.stale.isChecked() else ()),
            "--json",
        )
