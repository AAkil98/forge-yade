# SPDX-License-Identifier: MIT
"""The window: one simulation, its specimen beside its curve, step by step.

Every action is in the menus, so all of them can be reached from the keyboard
(APP-15).
"""

from __future__ import annotations

from dataclasses import replace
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
from forge_app.errors import CantOpenError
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
from forge_app.units import written

if TYPE_CHECKING:
    from collections.abc import Callable

    from forge_app.colours import Theme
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


class Window(QMainWindow):
    """The app's window."""

    def __init__(self, tests: Path) -> None:
        """Make the window. `tests` holds a folder for each kind of test."""
        super().__init__()
        self._tests = tests
        self._run: Run | None = None
        self._snapshot: Snapshot | None = None
        self._look = Look()
        self._timer = QTimer(self, interval=FRAME_TIME)
        self._timer.timeout.connect(self._play_on)
        self._follower = QTimer(self, interval=FOLLOW_TIME)
        self._follower.timeout.connect(self._follow)
        self._row_under_mouse = -1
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

    def _make_menus(self) -> None:
        """Make every action, in the menu that it's in."""
        self._actions: list[QAction] = []
        file = self.menuBar().addMenu("&File")
        opened = file.addAction("&Open a simulation…")
        opened.setShortcut(QKeySequence.StandardKey.Open)
        opened.triggered.connect(self.choose_run)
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
        page.addWidget(self.title)
        page.addWidget(self.about)
        page.addWidget(halves, 1)
        page.addLayout(bottom)

        self.pages = QStackedWidget()
        self.pages.addWidget(self._welcome())
        self.pages.addWidget(shown)
        self.setCentralWidget(self.pages)
        self._show_playing(playing=False)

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
        text = QLabel("Open a simulation to watch its specimen being tested.")
        button = QPushButton("Open a simulation…")
        button.clicked.connect(self.choose_run)
        column.addStretch()
        column.addWidget(text, alignment=Qt.AlignmentFlag.AlignHCenter)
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
            run = open_run(folder, self._tests)
            first = read_snapshot(run.frames[0].path)
        except CantOpenError as error:
            self.tell(error)
            return False
        self._look = replace(self._look, colouring=DAMAGE)
        self._row_under_mouse = -1
        self._offer_colours(first)
        self.specimen.start(first)
        self.specimen.look_from_the_front()
        self.pages.setCurrentIndex(1)
        self._enable(on=True)
        self._show_run(run, len(run.frames) - 1 if run.running else 0)
        return True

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
            run = open_run(self._run.folder, self._tests)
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
        self.specimen.set_background(parts(theme.surface))
