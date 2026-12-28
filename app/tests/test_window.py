# SPDX-License-Identifier: MIT
"""The app's real window, used as a person would (the interface's spec, §5.1)."""

from __future__ import annotations

import gc
import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest
import shiboken6
from forge_app.colours import DARK, LIGHT
from forge_app.window import Window
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QGuiApplication, QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu, QMessageBox

if TYPE_CHECKING:
    from collections.abc import Iterator

    import numpy.typing as npt
    from forge_app.colours import Theme
    from forge_app.errors import CantOpenError
    from PySide6.QtGui import QAction
    from pytestqt.qtbot import QtBot

LAPTOP = (1280, 800)
"""The smallest screen that it has to fit, in points (APP-15)."""

LAST = 2
"""The last of the example's three snapshots, and of its curve's three rows."""


@pytest.fixture
def window(qtbot: QtBot, tests: Path) -> Iterator[Window]:
    """Return the window, on the screen and in light colours."""
    QGuiApplication.styleHints().setColorScheme(Qt.ColorScheme.Light)
    made = Window(tests)
    qtbot.addWidget(made)
    made.show()
    qtbot.waitExposed(made)
    yield made
    QGuiApplication.styleHints().unsetColorScheme()


@pytest.fixture
def opened(window: Window, run: Path) -> Window:
    """Return the window with a simulation open."""
    assert window.open(run)
    return window


def picture(window: Window) -> npt.NDArray[np.uint8]:
    """Return the specimen's picture: rows of pixels, each red, green and blue."""
    image = window.specimen.grabFramebuffer()
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    pixels = np.frombuffer(image.constBits(), np.uint8)
    return pixels.reshape(image.height(), image.width(), 4)[..., :3].copy()


def drawn(window: Window) -> int:
    """Return how many pixels aren't the background."""
    seen = picture(window)
    return int((seen != seen[0, 0]).any(axis=-1).sum())


def in_menus(window: Window) -> list[QAction]:
    """Return every action, wherever it is in the menus."""

    def of(menu: QMenu) -> list[QAction]:
        found = []
        for action in menu.actions():
            inner = action.menu()
            if isinstance(inner, QMenu):
                found += of(inner)
            elif not action.isSeparator():
                found.append(action)
        return found

    menus = [bar.menu() for bar in window.menuBar().actions()]
    return [found for menu in menus if isinstance(menu, QMenu) for found in of(menu)]


def test_it_starts_by_asking_for_a_simulation(window: Window) -> None:
    """And offers nothing that needs one."""
    assert window.pages.currentIndex() == 0
    usable = [action.text() for action in in_menus(window) if action.isEnabled()]
    assert usable == ["&Open a simulation…", "&Close the window"]


def test_a_simulation_shows_its_specimen_its_curve_and_what_it_is(
    opened: Window,
) -> None:
    """At its start."""
    assert opened.title.text() == "Uniaxial compression"
    assert "Material cc-400-cpm: Given, from the literature." in opened.about.text()
    assert "Finished after 200 steps" in opened.about.text()
    assert opened.place.text() == "Snapshot 1 of 3, step 0, 0.00 ms"
    assert opened.values.text() == (
        "Compressive strain: 0.00 %    Compressive stress: 0.00 MPa"
    )
    assert drawn(opened) > 0.1 * picture(opened)[..., 0].size


def test_the_specimen_the_curve_and_the_numbers_go_on_together(
    opened: Window,
) -> None:
    """From snapshot to snapshot."""
    first = picture(opened)
    opened.slider.setValue(LAST)
    assert opened.place.text() == "Snapshot 3 of 3, step 200, 0.0250 ms"
    assert "Compressive stress: 0.824 MPa" in opened.values.text()
    assert (picture(opened) != first).any()


def test_playing_goes_to_the_end_and_stops(opened: Window, qtbot: QtBot) -> None:
    """Then starts over; and it can be paused."""
    opened.play_action.trigger()
    assert opened.playing
    assert opened.play_button.text() == "Pause"
    qtbot.waitUntil(lambda: not opened.playing, timeout=5000)
    assert opened.slider.value() == LAST
    opened.play_action.trigger()
    assert (opened.playing, opened.slider.value()) == (True, 0)
    opened.play_action.trigger()
    assert not opened.playing
    assert opened.play_button.text() == "Play"


def test_a_click_on_the_curve_goes_there(opened: Window) -> None:
    """To the nearest snapshot. The mouse alone only reads the values there."""
    box = opened.curve.getPlotItem().getViewBox()
    x, y = (axis.values[-1] for axis in (opened._run.x, opened._run.y))  # type: ignore[union-attr]  # noqa: SLF001 - it's open
    place = box.mapViewToScene(QPointF(x, y))
    point = opened.curve.mapFromScene(place)
    assert isinstance(point, QPoint)
    opened.curve.hovered.emit(LAST)
    assert "0.824 MPa" in opened.values.text()
    assert opened.slider.value() == 0
    opened.curve.hovered.emit(-1)
    assert "0.00 MPa" in opened.values.text()
    left, plain = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
    QTest.mouseClick(opened.curve.viewport(), left, plain, point - QPoint(2, 0))
    assert opened.slider.value() == LAST


@pytest.mark.parametrize("change", ["bonds", "stress", "movement", "cut", "turn"])
def test_each_way_of_looking_changes_the_picture(opened: Window, change: str) -> None:
    """And says so, in words, where it was chosen."""
    opened.slider.setValue(LAST)
    before = picture(opened)
    menus = {
        "bonds": (opened.show_menu, "Bonds"),
        "stress": (opened.colour_menu, "Stress zz"),
        "movement": (opened.movement_menu, "5 times"),
    }
    if change in menus:
        menu, text = menus[change]
        next(a for a in menu.actions() if a.text() == text).trigger()
        assert any(b.text().endswith(f": {text}") for b, *_ in opened._buttons)  # noqa: SLF001 - what the buttons say
    elif change == "cut":
        opened.cut_action.trigger()
        assert opened.cut_slider.isEnabled()
    else:
        opened.specimen.turn(30, 10)
    after = picture(opened)
    assert (after != before).any()
    assert drawn(opened) > 0


def test_choosing_a_stress_leaves_the_bonds(opened: Window) -> None:
    """Which have none."""
    opened.show_menu.actions()[1].trigger()
    assert opened.scale.accessibleName().startswith("Damage of each bond")
    opened.colour_menu.actions()[1].trigger()
    assert opened.show_menu.actions()[0].isChecked()
    assert opened.scale.accessibleName().startswith("Stress xx")


@pytest.mark.req("APP-15")
def test_every_action_has_a_key_of_its_own(opened: Window) -> None:
    """Also once a second simulation is open, which lists the stresses again."""
    assert opened.open(opened._run.folder)  # type: ignore[union-attr]  # noqa: SLF001 - it's open
    actions = in_menus(opened)
    keys = [action.shortcut().toString() for action in actions]
    assert all(keys), [a.text() for a in actions if a.shortcut().isEmpty()]
    assert len(set(keys)) == len(keys)
    for action in actions:
        if action.text() not in {"&Open a simulation…", "&Close the window"}:
            action.trigger()


@pytest.mark.req("APP-15")
def test_it_fits_a_laptop(opened: Window) -> None:
    """With the longest choices, and long names."""
    for menu in (opened.colour_menu, opened.movement_menu):
        max(menu.actions(), key=lambda action: len(action.text())).trigger()
    opened.about.setText("a-very-long-name-of-a-material-indeed " * 6)
    needed = opened.minimumSizeHint()
    assert (needed.width(), needed.height()) <= LAPTOP
    assert needed.height() <= LAPTOP[1]


def test_a_window_that_is_gone_leaves_the_others_picture(
    opened: Window, tests: Path, run: Path
) -> None:
    """Whenever Python frees it, also while the other one is drawing."""
    gone = Window(tests)
    gone.show()
    assert gone.open(run)
    assert drawn(gone) > 0
    before = picture(opened)
    shiboken6.delete(gone)
    opened.specimen.makeCurrent()
    del gone
    gc.collect()
    assert (picture(opened) == before).all()


CLOSED_ONCE_DRAWN = """
import sys
from forge_app import __main__ as app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
opens = app.Window.open
def open_then_close(window, run):
    app.kept = window, QApplication.instance()
    later = Qt.ConnectionType.QueuedConnection
    window.specimen.frameSwapped.connect(window.close, later)
    return opens(window, run)
app.Window.open = open_then_close
sys.exit(app.main())
"""


def test_the_app_ends_without_a_complaint(run: Path) -> None:
    """Started in a program of its own, then closed.

    Python still holds the window and Qt at the very end, when it frees them in
    an order of its own.
    """
    done = subprocess.run(  # noqa: S603 - the app itself, on this test's own run
        [sys.executable, "-c", CLOSED_ONCE_DRAWN, str(run)],
        cwd=Path(__file__).parents[1],
        capture_output=True,
        text=True,
        timeout=25,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    assert "Traceback" not in done.stderr, done.stderr


def background(window: Window) -> str:
    """Return the colour behind the specimen."""
    return "#" + "".join(f"{value:02x}" for value in picture(window)[0, 0])


@pytest.mark.parametrize("theme", [LIGHT, DARK], ids=["light", "dark"])
def test_the_background_is_the_themes(opened: Window, theme: Theme) -> None:
    """Exactly, with nothing of the window showing through."""
    opened.use_theme(theme)
    assert background(opened) == theme.surface


def test_it_follows_the_systems_colours(opened: Window) -> None:
    """As soon as they change. A Linux without a desktop has light ones only."""
    system = QGuiApplication.styleHints()
    system.setColorScheme(Qt.ColorScheme.Dark)
    dark = system.colorScheme() == Qt.ColorScheme.Dark
    assert background(opened) == (DARK if dark else LIGHT).surface


@pytest.mark.req("APP-13")
def test_what_went_wrong_is_said_with_the_log_at_hand(
    window: Window, run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """What happened, what it means and what to do; the window goes on."""
    said = []

    def read(box: QMessageBox) -> int:
        buttons = [button.text() for button in box.buttons()]
        said.append((box.text(), box.informativeText(), buttons))
        return 0

    monkeypatch.setattr(QMessageBox, "exec", read)
    (run / "log.txt").write_text("what YADE said")
    (run / "series.csv").unlink()
    assert not window.open(run)
    ((what, then, buttons),) = said
    assert "series.csv" in what
    assert "Nothing was changed" in then
    assert "copy them again" in then
    assert "Show the log" in buttons
    assert window.pages.currentIndex() == 0


@pytest.mark.req("APP-13")
def test_a_snapshot_that_goes_missing_stops_the_playing(
    opened: Window, run: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Once, and the others can still be seen."""
    said: list[CantOpenError] = []
    monkeypatch.setattr(opened, "tell", said.append)
    (run / "snapshots" / "000000100.vtp").unlink()
    opened.play_action.trigger()
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert not opened.playing
    opened.slider.setValue(LAST)
    assert opened.place.text().startswith("Snapshot 3 of 3")
    assert len(said) == 1


@pytest.mark.req("APP-13")
def test_a_computer_that_cant_draw_is_told_so(
    window: Window, run: Path, qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Rather than crash, as VTK would. The curve and the numbers go on."""
    said: list[CantOpenError] = []
    monkeypatch.setattr(window, "tell", said.append)
    monkeypatch.setattr("forge_app.specimen.NEEDED", (99, 0))
    assert window.open(run)
    qtbot.waitUntil(lambda: bool(said), timeout=5000)
    assert "graphics can't draw" in said[0].what
    window.slider.setValue(LAST)
    window.specimen.turn(10, 0)
    assert "Compressive stress: 0.824 MPa" in window.values.text()
    assert drawn(window) == 0
    assert len(said) == 1
