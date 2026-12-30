# SPDX-License-Identifier: MIT
"""The window: one simulation, its specimen beside its curve, step by step.

It also starts studies. Then a list shows what's done, and what to watch. A page of
its own has a study's results.

Every action is in the menus, so all of them can be reached from the keyboard
(APP-15).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import QSignalBlocker, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QDesktopServices,
    QGuiApplication,
    QKeySequence,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSlider,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from forge_app.colours import DARK, LIGHT, parts
from forge_app.curve import CurveView
from forge_app.errors import CantOpenError, NotYetError
from forge_app.progress import WORDS, Progress
from forge_app.results import read_results
from forge_app.results_page import ChooseResults, ResultsPage, arguments
from forge_app.runs import open_run
from forge_app.scale import Scale
from forge_app.snapshots import (
    BOND_DAMAGE,
    DAMAGE,
    read_snapshot,
    sampled,
    stress_colouring,
)
from forge_app.specimen import NEEDED, ZOOM_PER_NOTCH, Look, SpecimenView
from forge_app.start import LOOK_TIME, StartStudy
from forge_app.units import written

if TYPE_CHECKING:
    from collections.abc import Callable

    from PySide6.QtGui import QCloseEvent

    from forge_app.colours import Theme
    from forge_app.commands import Command, Forge
    from forge_app.runs import Run
    from forge_app.snapshots import Colouring, Snapshot

FRAME_TIME = 90
"""How long each snapshot is shown while it plays, in ms."""

FOLLOW_TIME = 500
"""How often a running simulation's files are read again, in ms.

Qt can say when a file changes, but not reliably for one that a container writes.
"""

MOVEMENTS = (1, 5, 20)
"""How many times larger than they are the movements can be drawn."""

TURN = 10.0
"""How far a key turns the specimen, in degrees."""

CUT_STEP = 0.05
"""How far a key moves the cut, as a share of the specimen."""

START_CUT = 0.5

NOTHING_TO_SEE = {"coming", "never", "waiting", "interrupted"}
"""The states of a simulation that isn't worth opening unasked."""

WELCOME, SHOWN, AWAITED, RESULTS = range(4)
"""The window's pages: before anything is open, a simulation, what's to come, and a
study's results."""


@dataclass
class Study:
    """A study that was started from this window."""

    name: str
    command: Command
    progress: Progress
    runs: Path
    """The folder that holds its simulations' folders."""
    typed: str
    """What one would type to do the same (APP-1)."""
    stopping: bool = False
    """Whether the user wants it to stop."""
    stop_sent: bool = False
    over: bool = False
    unreadable: bool = False
    """Whether the user was told that something forge says can't be read."""


class Window(QMainWindow):
    """The app's window."""

    def __init__(self, forge: Forge) -> None:
        """Make the window, for a folder that holds forge."""
        super().__init__()
        self._forge = forge
        self.study: Study | None = None
        """The study that was started from here last."""
        self._watched: str | None = None
        """The study's simulation that was chosen, by its ID."""
        self._awaiting = False
        self._closing = False
        self._run: Run | None = None
        self._snapshot: Snapshot | None = None
        self._look = Look()
        self._timer = QTimer(self, interval=FRAME_TIME)
        self._timer.timeout.connect(self._play_on)
        self._follower = QTimer(self, interval=FOLLOW_TIME)
        self._follower.timeout.connect(self._follow)
        self._row_under_mouse = -1
        self._listener = QTimer(self, interval=FOLLOW_TIME)
        self._listener.timeout.connect(self._listen)
        self._results_of: str | None = None
        """The study whose results the page holds."""
        self._asked_for = ""
        """The study whose results forge was asked for last."""
        self._asked: Command | None = None
        self._asker = QTimer(self, interval=LOOK_TIME)
        self._asker.timeout.connect(self._results_answered)
        self.setWindowTitle("forge")
        self._make_widgets()
        self._make_menus()
        self._arrange()
        self._take_theme()
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._take_theme)
        self.resize(1200, 740)
        self._enable(on=False)

    # What it's made of.

    def _make_widgets(self) -> None:
        """Make what the window shows."""
        self.specimen = SpecimenView()
        # Queued, since it's said in the middle of drawing.
        self.specimen.unable.connect(
            self._cannot_draw, Qt.ConnectionType.QueuedConnection
        )
        self.curve = CurveView()
        self.scale = Scale()
        self.title = QLabel()
        self.about = QLabel()
        self.values = QLabel()
        self.place = QLabel()
        for label in (self.title, self.about, self.values, self.place):
            label.setTextFormat(Qt.TextFormat.PlainText)
        for label in (self.about, self.values):
            label.setWordWrap(True)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setAccessibleName("Snapshot")
        self.slider.valueChanged.connect(self.show_frame)
        self.cut_slider = QSlider(Qt.Orientation.Horizontal)
        self.cut_slider.setAccessibleName("How deep the specimen is cut open")
        self.cut_slider.setMaximum(100)
        self.cut_slider.setValue(round(START_CUT * 100))
        self.cut_slider.setFixedWidth(100)
        self.cut_slider.setEnabled(False)
        self.cut_slider.valueChanged.connect(self._cut_moved)
        self.curve.chosen.connect(self._row_chosen)
        self.curve.hovered.connect(self._row_hovered)
        self.list = QListWidget()
        self.list.setAccessibleName("The study's simulations")
        self.list.setMinimumWidth(150)
        self.list.currentRowChanged.connect(self._specimen_chosen)
        self.progress = QLabel()
        self.progress.setTextFormat(Qt.TextFormat.PlainText)
        self.progress.setWordWrap(True)
        self.awaited = QLabel()
        self.awaited.setTextFormat(Qt.TextFormat.PlainText)
        self.awaited.setWordWrap(True)
        self.awaited.setMinimumWidth(400)
        self.awaited.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.results = ResultsPage()
        self.results.opened.connect(self._open_result)
        self.results.start_wanted.connect(self._start_again)
        self.results.command_wanted.connect(self.show_command)
        self.back_button = QPushButton("Back to the results")

    def _make_menus(self) -> None:
        """Make every action, in the menu that it's in."""
        self._actions: list[QAction] = []
        file = self.menuBar().addMenu("&File")
        self.start_action = file.addAction("&Start a study…")
        self.start_action.setShortcut(QKeySequence.StandardKey.New)
        self.start_action.triggered.connect(self.choose_study)
        opened = file.addAction("&Open a simulation…")
        opened.setShortcut(QKeySequence.StandardKey.Open)
        opened.triggered.connect(self.choose_run)
        self.choose_results_action = file.addAction("Open a study's &results…")
        self.choose_results_action.setShortcut(QKeySequence("Ctrl+Shift+O"))
        self.choose_results_action.triggered.connect(self.choose_results)
        closed = file.addAction("&Close the window")
        closed.setShortcut(QKeySequence.StandardKey.Close)
        closed.triggered.connect(self.close)

        play = self.menuBar().addMenu("&Play")
        self.play_action = self._action(play, "&Play", "Space", self.play_or_pause)
        play.addSeparator()
        self._action(play, "&Next snapshot", "Right", lambda: self._go(1))
        self._action(play, "P&revious snapshot", "Left", lambda: self._go(-1))
        self._action(play, "&First snapshot", "Home", lambda: self.slider.setValue(0))
        self._action(
            play,
            "&Last snapshot",
            "End",
            lambda: self.slider.setValue(self.slider.maximum()),
        )

        view = self.menuBar().addMenu("&View")
        self.show_menu = self._choices(
            view.addMenu("&Show"),
            [("Spheres", "S", False), ("Bonds", "B", True)],
            lambda bonds: self._change(bonds=bonds),
        )
        # The stress's components come with the first simulation.
        self.colour_menu = view.addMenu("&Colour by")
        self.movement_menu = self._choices(
            view.addMenu("&Movement"),
            [
                (f"{times} times" if times > 1 else "As it is", key, times)
                for times, key in zip(MOVEMENTS, "123", strict=True)
            ],
            lambda times: self._change(movement=times),
        )
        view.addSeparator()
        self.cut_action = self._action(view, "Cut &open", "C", self._cut)
        self.cut_action.setCheckable(True)
        self._action(view, "Cut &deeper", "]", lambda: self._cut_by(CUT_STEP))
        self._action(view, "Cut &less deep", "[", lambda: self._cut_by(-CUT_STEP))
        view.addSeparator()
        eye = self.specimen
        for text, key, act in (
            ("Turn left", "Shift+Left", lambda: eye.turn(-TURN, 0)),
            ("Turn right", "Shift+Right", lambda: eye.turn(TURN, 0)),
            ("Turn up", "Shift+Up", lambda: eye.turn(0, -TURN)),
            ("Turn down", "Shift+Down", lambda: eye.turn(0, TURN)),
            ("Zoom in", "+", lambda: eye.zoom(ZOOM_PER_NOTCH)),
            ("Zoom out", "-", lambda: eye.zoom(1 / ZOOM_PER_NOTCH)),
            ("From the front", "F", eye.look_from_the_front),
        ):
            self._action(view, text, key, act)

        study = self.menuBar().addMenu("S&tudy")
        self._study_actions = [
            study.addAction(text)
            for text in (
                "&Stop",
                "Watch the &next specimen",
                "Watch the &previous specimen",
                "Show the &command",
            )
        ]
        self.stop_action, following, previous, self.typed_action = self._study_actions
        for action, key, act in (
            (self.stop_action, "Ctrl+.", self.ask_to_stop),
            (following, "Ctrl+Down", lambda: self._watch_beside(1)),
            (previous, "Ctrl+Up", lambda: self._watch_beside(-1)),
            (self.typed_action, "Ctrl+K", self.show_command),
        ):
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(lambda _checked=False, act=act: act())
            action.setEnabled(False)
        study.addSeparator()
        self._make_results_actions(study)

    def _make_results_actions(self, menu: QMenu) -> None:
        """Make what's done with a study's results."""
        self.results_action = menu.addAction("Show the &results")
        self._page_actions = [
            menu.addAction("&Open the chosen specimen"),
            menu.addAction("Show every curve &alike"),
        ]
        for action, key, act in zip(
            (self.results_action, *self._page_actions),
            ("Ctrl+R", "Ctrl+Return", "Ctrl+0"),
            (self.show_results, self.results.open_chosen, self.results.show_all_alike),
            strict=True,
        ):
            action.setShortcut(QKeySequence(key))
            action.triggered.connect(lambda _checked=False, act=act: act())
            action.setEnabled(False)
        self.back_button.clicked.connect(self.results_action.trigger)

    def _action(
        self, menu: QMenu, text: str, key: str, act: Callable[[], object]
    ) -> QAction:
        """Add an action that needs a simulation to be open."""
        action = menu.addAction(text)
        action.setShortcut(QKeySequence(key))
        action.triggered.connect(lambda _checked=False: act())
        self._actions.append(action)
        return action

    def _choices[T](
        self, menu: QMenu, choices: list[tuple[str, str, T]], act: Callable[[T], None]
    ) -> QMenu:
        """Fill a menu with choices, of which one holds: the first, to start."""
        menu.clear()
        group = QActionGroup(menu)
        for text, key, value in choices:
            action = self._action(menu, text, key, partial(act, value))
            action.setCheckable(True)
            group.addAction(action)
        group.actions()[0].setChecked(True)
        return menu

    def _arrange(self) -> None:
        """Put everything in its place."""
        large = self.title.font()
        large.setPointSizeF(large.pointSizeF() * 1.4)
        large.setBold(True)
        self.title.setFont(large)

        left = QWidget()
        column = QVBoxLayout(left)
        column.setContentsMargins(0, 0, 8, 0)
        column.addLayout(self._tools())
        column.addWidget(self.specimen, 1)
        column.addWidget(self.scale)
        right = QWidget()
        column = QVBoxLayout(right)
        column.setContentsMargins(8, 0, 0, 0)
        column.addWidget(self.curve, 1)
        column.addWidget(self.values)
        halves = QSplitter()
        halves.addWidget(left)
        halves.addWidget(right)
        halves.setSizes([620, 540])
        halves.setChildrenCollapsible(False)

        self.play_button = QPushButton()
        self.play_button.clicked.connect(self.play_action.trigger)
        bottom = QHBoxLayout()
        bottom.addWidget(self.play_button)
        bottom.addWidget(self.slider, 1)
        bottom.addWidget(self.place)

        shown = QWidget()
        page = QVBoxLayout(shown)
        page.setContentsMargins(16, 12, 16, 12)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.back_button)
        page.addLayout(top)
        page.addWidget(self.about)
        page.addWidget(halves, 1)
        page.addLayout(bottom)
        self._arrange_pages(shown)

    def _arrange_pages(self, shown: QWidget) -> None:
        """Put the pages beside a study's list, and its bar below them."""
        waiting = QWidget()
        column = QVBoxLayout(waiting)
        column.addStretch()
        column.addWidget(self.awaited, alignment=Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()
        self.pages = QStackedWidget()
        for one in (self._welcome(), shown, waiting, self.results):
            self.pages.addWidget(one)
        self.pages.currentChanged.connect(self._allow)
        beside = QSplitter()
        beside.addWidget(self.list)
        beside.addWidget(self.pages)
        beside.setStretchFactor(1, 1)
        beside.setSizes([190, 1010])
        beside.setChildrenCollapsible(False)
        whole = QWidget()
        rows = QVBoxLayout(whole)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        rows.addWidget(beside, 1)
        rows.addWidget(self._study_bar())
        self.setCentralWidget(whole)
        self.list.hide()
        self.bar.hide()
        self._show_playing(playing=False)
        self._allow()

    def _study_bar(self) -> QWidget:
        """Return the bar at the bottom: how far the study is, and what to do."""
        self.bar = QWidget()
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(16, 8, 16, 8)
        row.addWidget(self.progress, 1)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.stop_action.trigger)
        typed = QPushButton("Show the command")
        typed.clicked.connect(self._show_studys_command)
        self.results_button = QPushButton("Show the results")
        self.results_button.clicked.connect(self._show_studys_results)
        row.addWidget(self.results_button)
        row.addWidget(typed)
        row.addWidget(self.stop_button)
        return self.bar

    def _tools(self) -> QHBoxLayout:
        """Return the row of what changes how the specimen looks."""
        tools = QHBoxLayout()
        self._buttons = []
        for name, menu in (
            ("Show", self.show_menu),
            ("Colour by", self.colour_menu),
            ("Movement", self.movement_menu),
        ):
            button = QPushButton()
            button.setMenu(menu)
            self._buttons.append((button, name, menu))
            tools.addWidget(button)
        cut = QCheckBox("Cut open")
        cut.clicked.connect(self.cut_action.trigger)
        self.cut_action.toggled.connect(cut.setChecked)
        tools.addWidget(cut)
        tools.addWidget(self.cut_slider)
        tools.addStretch()
        return tools

    def _welcome(self) -> QWidget:
        """Return what's there before a simulation is open."""
        page = QWidget()
        column = QVBoxLayout(page)
        text = QLabel(
            "Start a study, or open a simulation, to watch its specimen being tested."
        )
        column.addStretch()
        column.addWidget(text, alignment=Qt.AlignmentFlag.AlignHCenter)
        for name, act in (
            ("Start a study…", self.choose_study),
            ("Open a simulation…", self.choose_run),
            ("Open a study's results…", self.choose_results),
        ):
            button = QPushButton(name)
            button.clicked.connect(act)
            column.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        column.addStretch()
        return page

    # Opening a simulation.

    def choose_run(self) -> None:
        """Ask for a simulation's folder, and open it."""
        chosen = QFileDialog.getExistingDirectory(self, "Open a simulation")
        if chosen:
            self.open(Path(chosen))

    def open(self, folder: Path) -> bool:
        """Open a simulation; say what's wrong if it can't be. Return if it was."""
        self.pause()
        try:
            self._open(folder)
        except CantOpenError as error:
            self.tell(error)
            return False
        self._stop_asking()
        self._watched, self._awaiting = None, False
        with QSignalBlocker(self.list):
            self.list.setCurrentRow(-1)
        return True

    def _open(self, folder: Path) -> None:
        """Open a simulation, whether the user or the study's list asks for it."""
        run = open_run(folder, self._forge.tests)
        first = read_snapshot(run.frames[0].path)
        self._look = replace(self._look, colouring=DAMAGE)
        self._row_under_mouse = -1
        self._offer_colours(first)
        self.specimen.start(first)
        self.specimen.look_from_the_front()
        self.pages.setCurrentIndex(SHOWN)
        self._enable(on=True)
        self._show_run(run, len(run.frames) - 1 if run.running else 0)

    def _show_run(self, run: Run, index: int) -> None:
        """Show a simulation as far as it has got, at one of its snapshots."""
        self._run = run
        self.setWindowTitle(f"{run.test}, {run.material} - forge")
        self.title.setText(run.test)
        self.about.setText(
            f"Material {run.material}: {run.mark}.\n"
            f"Specimen {run.specimen}. {run.state}. Simulation {run.folder.name[:12]}."
        )
        self.curve.show_run(run, run.row(run.frames[index].step))
        with QSignalBlocker(self.slider):
            self.slider.setMaximum(len(run.frames) - 1)
            self.slider.setValue(index)
        if run.running:
            self._follower.start()
        else:
            self._follower.stop()
        self.show_frame(index)

    def _follow(self) -> None:
        """Show what a running simulation has written since, or how it ended.

        It stays at the newest snapshot, unless the user has gone back or is
        playing: then it stays where they are, or beside it once that snapshot
        is deleted.
        """
        if self._run is None:
            return
        at = self.slider.value()
        step = self._run.frames[at].step
        newest = at == self.slider.maximum() and not self.playing
        try:
            run = open_run(self._run.folder, self._forge.tests)
        except CantOpenError as error:
            self._follower.stop()
            self.pause()
            self.tell(error)
            return
        self._show_run(run, len(run.frames) - 1 if newest else run.frame_at(step))
        component = self._look.colouring.component
        if not run.running and component is not None:
            try:
                self._change(colouring=self._colouring(component))
            except CantOpenError as error:
                self.tell(error)

    def _offer_colours(self, first: Snapshot) -> None:
        """List what the spheres can be coloured by."""
        for action in self.colour_menu.actions():
            self._actions.remove(action)
        self._choices(
            self.colour_menu,
            [
                ("Damage", "D", None),
                *(
                    (f"Stress {name}", f"Alt+{index + 1}", index)
                    for index, name in enumerate(first.components)
                ),
            ],
            self._colour_by,
        )

    def tell(self, error: CantOpenError) -> None:
        """Say what happened, what it means, and what to do next (APP-13)."""
        box = QMessageBox(QMessageBox.Icon.Warning, "forge", error.what, parent=self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setInformativeText(f"{error.means}\n\n{error.then}")
        box.addButton(QMessageBox.StandardButton.Ok)
        if error.log is not None:
            log = QUrl.fromLocalFile(str(error.log))
            show = box.addButton("Show the log", QMessageBox.ButtonRole.HelpRole)
            show.clicked.connect(lambda: QDesktopServices.openUrl(log))
        box.exec()

    def _cannot_draw(self) -> None:
        """Say that the specimen will stay empty on this computer."""
        needed, found = (
            ".".join(map(str, version))
            for version in (NEEDED, self.specimen.context().format().version())
        )
        self.tell(
            CantOpenError(
                what="This computer's graphics can't draw the specimen.",
                means="The curve and the numbers still work, and no file is affected.",
                then=f"Update the graphics driver: the app needs OpenGL {needed},"
                f" and found {found}."
                " A remote desktop often has less than the computer itself.",
            )
        )

    # Starting a study, and what becomes of it.

    def choose_study(self) -> None:
        """Ask which study to start, and say how long it should take."""
        if not self._forge.can_start:
            self.tell(
                CantOpenError(
                    what="The app can't start studies on Windows yet.",
                    means="It opens simulations that were made elsewhere.",
                    then="Start the study on a Mac or on Linux.",
                )
            )
            return
        self._choose_study(None)

    def _choose_study(self, study: str | None) -> None:
        """Ask it, with a study chosen already if one is named."""
        self.dialog = StartStudy(self._forge, self, study)
        self.dialog.accepted.connect(self._start_study)
        self.dialog.open()

    def _start_study(self) -> None:
        """Start what the dialog says, and wait for its first specimen."""
        plan, chosen = self.dialog.plan, self.dialog.arguments()
        if plan is None:
            return
        try:
            runs = self._forge.runs()
            command = self._forge.start(*chosen)
        except CantOpenError as error:
            self.tell(error)
            return
        if self.study is not None:
            self.study.command.forget()
        progress = Progress(plan, self.dialog.at_once.value())
        name = self.dialog.study.currentText()
        self.study = Study(name, command, progress, runs, self._forge.typed(*chosen))
        self._stop_asking()
        if self._results_of == name:
            # There will be more of them.
            self._results_of = None
        self._watched = None
        with QSignalBlocker(self.list):
            self.list.clear()
        self.list.show()
        self.bar.show()
        self.start_action.setEnabled(False)
        for action in self._study_actions:
            action.setEnabled(True)
        self.stop_button.setEnabled(True)
        self._await("The first specimen shows here once it's being tested.")
        self._allow()
        self._listener.start()
        self._listen()

    def _listen(self) -> None:
        """Take in what forge has said since, and show it."""
        study = self.study
        if study is None or study.over:
            return
        # Asked first: whatever it said before it ended is there by then.
        code = study.command.ended()
        unread = [self._take_in(study, line) for line in study.command.new_lines()]
        if study.stopping and study.progress.planned and not study.stop_sent:
            study.command.stop()
            study.stop_sent = True
        told_all = True
        if code is not None:
            study.over = True
            told_all = study.progress.end()
        self._show_study(study)
        if self._watched is None:
            runs = study.progress.runs
            begun = [i for i in runs if i.state not in NOTHING_TO_SEE]
            if begun and self._awaiting:
                self._watch(runs.index(begun[0]))
        elif self._awaiting:
            self._show_awaited(study)
        if code is not None:
            self._study_ended(study, code, told_all=told_all)
        # Last, since the window goes on while a message is shown.
        for error in unread:
            if error is not None and not study.unreadable:
                study.unreadable = True
                self.tell(error)

    def _take_in(self, study: Study, line: str) -> CantOpenError | None:
        """Take in an event, or return why it can't be read."""
        try:
            study.progress.tell(line)
        except CantOpenError as error:
            return error
        return None

    def _show_study(self, study: Study) -> None:
        """Show how far a study is, and each of its simulations."""
        runs = study.progress.runs
        with QSignalBlocker(self.list):
            if self.list.count() != len(runs):
                self.list.clear()
                self.list.addItems([item.name for item in runs])
            for row, item in enumerate(runs):
                shown = self.list.item(row)
                shown.setText(f"{item.name}: {WORDS[item.state]}")
                shown.setToolTip(item.why or shown.text())
        said = study.progress.summary()
        if study.stopping and not study.over:
            said = f"Stopping. {study.progress.counts()}" if runs else "Stopping…"
        self.progress.setText(said)

    def _study_ended(self, study: Study, code: int, *, told_all: bool) -> None:
        """Say how a study ended, once forge has."""
        self._listener.stop()
        self.start_action.setEnabled(True)
        self.stop_action.setEnabled(False)
        self.stop_button.setEnabled(False)
        if self._closing:
            self.close()
            return
        self._allow()
        progress = study.progress
        said = progress.counts() if progress.planned else "It didn't start"
        if study.stopping:
            said = f"Stopped. {said}. Starting it again makes only the missing ones"
        self.progress.setText(f"{said}.")
        if self._awaiting and self._watched is None:
            self.awaited.setText("No specimen was tested.")
        if study.stopping or told_all:
            return
        what = "forge stopped before the study's end"
        if not progress.planned:
            what = "The study couldn't be started"
        self.tell(
            CantOpenError(
                what=f"{what} (exit code {code}): {study.command.problem()}",
                means="The simulations that finished are kept.",
                then="If it's Docker that stopped, start it. Then start the study"
                " again: only the missing simulations are run.",
                log=study.command.errors,
            )
        )

    def _await(self, said: str) -> None:
        """Show, instead of a simulation, what it's waiting for."""
        self.pause()
        self._follower.stop()
        self._run = self._snapshot = None
        self._awaiting = True
        self._enable(on=False)
        self.awaited.setText(said)
        self.pages.setCurrentIndex(AWAITED)

    def _specimen_chosen(self, row: int) -> None:
        """Watch the simulation that was chosen in the list."""
        if self.study is not None and row >= 0:
            self._watch(row)

    def _watch_beside(self, by: int) -> None:
        """Watch the simulation after the one that's chosen, or before it."""
        row = self.list.currentRow() + by
        if 0 <= row < self.list.count():
            self.list.setCurrentRow(row)

    def _watch(self, row: int) -> None:
        """Watch one of the study's simulations, as soon as there's something."""
        if self.study is None:
            return
        self._stop_asking()
        with QSignalBlocker(self.list):
            self.list.setCurrentRow(row)
        self._watched = self.study.progress.runs[row].id
        self._await("")
        self._show_awaited(self.study)

    def _show_awaited(self, study: Study) -> None:
        """Open the simulation that was chosen, or say why it can't be yet."""
        item = study.progress.item(self._watched or "")
        if item.state == "coming":
            self.awaited.setText(f"{item.name} hasn't started yet.")
            return
        goes_on = item.state in {"running", "held"}
        why = item.why
        try:
            self._open(study.runs / item.id)
        except NotYetError as error:
            if goes_on:
                self.awaited.setText(f"{item.name} is being put together.")
                return
            why = why or error.what
        except CantOpenError as error:
            why = why or error.what
        self._awaiting = False
        if self.pages.currentIndex() == AWAITED:
            said = f"{item.name}: {WORDS[item.state]}."
            # Of one that never ran, forge has said enough.
            if item.state not in {"waiting", "never", "interrupted"}:
                said += f"\n\n{why}"
            self.awaited.setText(said)

    def show_command(self) -> None:
        """Show what one would type to get what the page shows (APP-1)."""
        if self.pages.currentIndex() == RESULTS and self._results_of is not None:
            self._show_typed(self._forge.typed(*arguments(self._results_of)))
        else:
            self._show_studys_command()

    def _show_studys_command(self) -> None:
        """Show what one would type to start the same study."""
        if self.study is not None:
            self._show_typed(self.study.typed)

    def _show_typed(self, typed: str) -> None:
        """Show a command, so that it can be copied."""
        box = QMessageBox(QMessageBox.Icon.NoIcon, "forge", "", parent=self)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText("In a terminal, this does the same:")
        box.setInformativeText(typed)
        box.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.TextSelectableByKeyboard
        )
        box.exec()

    def ask_to_stop(self) -> None:
        """Stop the study, if that's what the user means."""
        if self.study is None or self.study.over:
            return
        said = "What has finished is kept. What's running starts over next time."
        if self._ask("Stop the study?", said, "Stop", "Go on") == "Stop":
            self._stop()

    def _stop(self) -> None:
        """Have forge stop, as soon as it can be told to."""
        if self.study is not None and not self.study.over:
            self.study.stopping = True
            self.stop_action.setEnabled(False)
            self.stop_button.setEnabled(False)
            self._listen()

    def _ask(self, what: str, more: str, *answers: str) -> str:
        """Ask the user, and return the answer. The last one is for Escape."""
        box = QMessageBox(QMessageBox.Icon.Question, "forge", what, parent=self)
        box.setInformativeText(more)
        buttons = [
            box.addButton(answer, QMessageBox.ButtonRole.ActionRole)
            for answer in answers
        ]
        box.setEscapeButton(buttons[-1])
        box.setDefaultButton(buttons[-1])
        box.exec()
        clicked = box.clickedButton()
        return clicked.text() if clicked is not None else answers[-1]

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's name
        """Ask what becomes of a study that's under way (APP-12)."""
        event.ignore()
        if self._closing and self.study is not None and not self.study.over:
            return
        finish, stop, stay = "Let it finish", "Stop it", "Cancel"
        answer = finish
        if self.study is not None and not self.study.over:
            answer = self._ask(
                "A study is still running.",
                "It can finish without the app. If you stop it, what has finished is"
                " kept.",
                *(finish, stop, stay),
            )
        # It may have ended while the question was there.
        if self.study is not None and self.study.over and answer != stay:
            self.study.command.forget()
            answer = finish
        if answer == finish:
            self._listener.stop()
            self._stop_asking()
            event.accept()
        elif answer == stop:
            # The window closes once forge has stopped.
            self._closing = True
            self._stop()

    # A study's results.

    def choose_results(self) -> None:
        """Ask which study's results to show."""
        if not self._forge.can_start:
            self.tell(
                CantOpenError(
                    what="The app can't open a study's results on Windows yet.",
                    means="It opens simulations that were made elsewhere.",
                    then="Open the results on a Mac or on Linux.",
                )
            )
            return
        self.dialog_for_results = ChooseResults(self._forge, self)
        self.dialog_for_results.accepted.connect(
            lambda: self._ask_for_results(self.dialog_for_results.study.currentText())
        )
        self.dialog_for_results.open()

    def show_results(self) -> None:
        """Show the results at hand, or else those of the study that has ended."""
        if self._results_of is not None:
            self._show_results_page()
        else:
            self._show_studys_results()

    def _show_studys_results(self) -> None:
        """Show the results of the study that was started here."""
        if self.study is None or not self.study.over:
            return
        if self._results_of == self.study.name:
            self._show_results_page()
        else:
            self._ask_for_results(self.study.name)

    def _ask_for_results(self, study: str) -> None:
        """Have forge work out a study's results, and wait for them."""
        self._stop_asking()
        self._leave_specimen()
        self._results_of, self._asked_for = None, study
        self.awaited.setText(f"Working out the results of {study}…")
        self.pages.setCurrentIndex(AWAITED)
        self._allow()
        try:
            self._asked = self._forge.start(*arguments(study))
        except CantOpenError as error:
            self._no_results(error)
            return
        self._asker.start()

    def _results_answered(self) -> None:
        """Show the results once forge has given them, or say why it can't."""
        code = None if self._asked is None else self._asked.ended()
        if self._asked is None or code is None:
            return
        self._asker.stop()
        if code:
            self._no_results(
                CantOpenError(
                    what=self._asked.problem(),
                    means="Its simulations are as they were.",
                    then="If it's Docker that isn't running, start it. Then open the"
                    " results again.",
                    log=self._asked.errors,
                )
            )
            return
        try:
            found = read_results(
                self._asked.output(), self._forge.runs(), self._forge.tests
            )
        except CantOpenError as error:
            self._no_results(error)
            return
        self._stop_asking()
        questions = {one.name: one.question for one in self._forge.studies()}
        self.results.show_results(found, questions.get(found.study, ""))
        self._results_of = found.study
        self._show_results_page()

    def _no_results(self, error: CantOpenError) -> None:
        """Say why a study's results can't be shown."""
        self.awaited.setText(f"The results of {self._asked_for} can't be shown.")
        self.tell(error)

    def _stop_asking(self) -> None:
        """Wait for no results any more.

        forge goes on, so that it writes them whole. It takes a second or two.
        """
        self._asker.stop()
        if self._asked is not None:
            self._asked.forget()
            self._asked = None

    def _show_results_page(self) -> None:
        """Show the results that are at hand."""
        self._stop_asking()
        self._leave_specimen()
        self.setWindowTitle(f"{self._results_of}, results - forge")
        self.pages.setCurrentIndex(RESULTS)
        self._allow()

    def _leave_specimen(self) -> None:
        """Show no simulation, and wait for none."""
        self._await("")
        self._watched, self._awaiting = None, False
        with QSignalBlocker(self.list):
            self.list.setCurrentRow(-1)

    def _open_result(self, simulation: str) -> None:
        """Open one of the specimens that the results are from."""
        try:
            folder = self._forge.runs() / simulation
        except CantOpenError as error:
            self.tell(error)
            return
        self.open(folder)

    def _start_again(self) -> None:
        """Ask to start the study whose results are shown, for what's missing."""
        if self.start_action.isEnabled():
            self._choose_study(self._results_of)

    def _allow(self) -> None:
        """Allow what goes with the page that's shown, and with the results."""
        ended = self.study is not None and self.study.over
        shown = self.pages.currentIndex() == RESULTS
        self.results_button.setEnabled(ended)
        self.results_action.setEnabled(
            not shown and (self._results_of is not None or ended)
        )
        self.back_button.setVisible(self._results_of is not None)
        self.results.start.setEnabled(self.start_action.isEnabled())
        self.typed_action.setEnabled(shown or self.study is not None)
        for action in self._page_actions:
            action.setEnabled(shown)

    # Going through its snapshots.

    def show_frame(self, index: int) -> None:
        """Show a snapshot, and where it is on the curve."""
        if self._run is None:
            return
        frame = self._run.frames[index]
        try:
            self._snapshot = read_snapshot(frame.path)
        except CantOpenError as error:
            if self._run.running and not frame.path.is_file():
                # forge has just deleted every second one: list them again.
                self._follow()
                return
            self.pause()
            self.tell(error)
            return
        if self._run.running:
            self._widen_scale()
        row = self._run.row(frame.step)
        self.curve.go_to(row)
        self._tell_values(row if self._row_under_mouse < 0 else self._row_under_mouse)
        self.place.setText(
            f"Snapshot {index + 1} of {len(self._run.frames)}, step {frame.step:,},"
            f" {written(self._snapshot.time * 1e3, 'ms')}"
        )
        self._draw()

    def play_or_pause(self) -> None:
        """Play from here, or from the start if this is the end."""
        if self._timer.isActive():
            self.pause()
            return
        if self.slider.value() == self.slider.maximum():
            self.slider.setValue(0)
        self._timer.start()
        self._show_playing(playing=True)

    def pause(self) -> None:
        """Stay at this snapshot."""
        self._timer.stop()
        self._show_playing(playing=False)

    @property
    def playing(self) -> bool:
        """Whether it's playing."""
        return self._timer.isActive()

    def _play_on(self) -> None:
        """Go to the next snapshot, and stop at the last."""
        self._go(1)
        if self.slider.value() == self.slider.maximum():
            self.pause()

    def _go(self, by: int) -> None:
        """Go some snapshots further, or back."""
        self.slider.setValue(self.slider.value() + by)

    def _show_playing(self, *, playing: bool) -> None:
        """Have the button say what it does next."""
        for one in (self.play_action, self.play_button):
            one.setText("Pause" if playing else "Play")

    def _row_chosen(self, row: int) -> None:
        """Go to the snapshot nearest to a place on the curve."""
        if self._run is not None:
            self.slider.setValue(self._run.nearest_frame(row))

    def _row_hovered(self, row: int) -> None:
        """Give the values under the mouse, or else those of the snapshot."""
        self._row_under_mouse = row
        if self._run is not None:
            shown = self._run.frames[self.slider.value()].step
            self._tell_values(row if row >= 0 else self._run.row(shown))

    def _tell_values(self, row: int) -> None:
        """Write what the test measured at a row of the curve."""
        if self._run is not None:
            measured = (self._run.x, self._run.y, *self._run.others)
            self.values.setText(
                "    ".join(
                    f"{one.label}: {written(float(one.values[row]), one.unit)}"
                    for one in measured
                )
            )

    # Changing how the specimen looks.

    def _change(self, **changes: object) -> None:
        """Change some of the look, and draw again."""
        self._look = replace(self._look, **changes)  # type: ignore[arg-type]  # each caller gives its own field's type
        self._draw()

    def _colour_by(self, component: int | None) -> None:
        """Colour the spheres by their damage, or by a component of their stress."""
        if self._run is None or self._snapshot is None:
            return
        try:
            colouring = self._colouring(component)
        except CantOpenError as error:
            self.tell(error)
            return
        # Bonds have a damage and no stress, so this shows the spheres again.
        self.show_menu.actions()[0].setChecked(True)
        self._change(colouring=colouring, bonds=False)

    def _colouring(self, component: int | None) -> Colouring:
        """Return the scale for the damage, or for a component of the stress.

        A stress has one scale for the whole simulation. While it runs nobody
        knows how far that goes, so it starts from the snapshot that's shown.
        """
        if component is None or self._run is None or self._snapshot is None:
            return DAMAGE
        shown = self._snapshot
        taken_in = [shown] if self._run.running else sampled(self._run.frames)
        return stress_colouring(component, shown.components, taken_in)

    def _widen_scale(self) -> None:
        """Have a stress's scale take in the snapshot that's shown, too."""
        now = self._look.colouring
        if now.component is not None:
            needed = self._colouring(now.component)
            if needed.high > now.high:
                self._look = replace(self._look, colouring=needed)

    def _cut(self) -> None:
        """Cut the specimen open, or close it again."""
        on = self.cut_action.isChecked()
        self.cut_slider.setEnabled(on)
        self._change(cut=self.cut_slider.value() / 100 if on else None)

    def _cut_by(self, share: float) -> None:
        """Move the cut, which opens the specimen if it's whole."""
        if not self.cut_action.isChecked():
            self.cut_action.trigger()
        self.cut_slider.setValue(self.cut_slider.value() + round(share * 100))

    def _cut_moved(self, percent: int) -> None:
        """Follow the slider of the cut."""
        if self.cut_action.isChecked():
            self._change(cut=percent / 100)

    def _draw(self) -> None:
        """Show the snapshot as it's to be looked at."""
        if self._snapshot is not None:
            self.specimen.present(self._snapshot, self._look)
            self.scale.show_colouring(
                BOND_DAMAGE if self._look.bonds else self._look.colouring
            )
        for button, name, menu in self._buttons:
            chosen = next((a.text() for a in menu.actions() if a.isChecked()), "")
            button.setText(f"{name}: {chosen}")

    # The window as a whole.

    def _enable(self, *, on: bool) -> None:
        """Allow what needs a simulation, or not."""
        for action in self._actions:
            action.setEnabled(on)

    def _take_theme(self) -> None:
        """Follow the system, light or dark."""
        dark = QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        self.use_theme(DARK if dark else LIGHT)

    def use_theme(self, theme: Theme) -> None:
        """Take these colours, where Qt doesn't see to it."""
        self.curve.set_theme(theme)
        self.results.set_theme(theme)
        self.specimen.set_background(parts(theme.surface))
