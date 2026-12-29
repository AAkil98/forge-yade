# SPDX-License-Identifier: MIT
"""Starting a study from the window, watching how far it is, and stopping it.

A stand-in takes forge's place, and prints what a real one printed (the
interface's spec, §5.1).
"""

from __future__ import annotations

import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from forge_app.commands import Command, Forge
from forge_app.start import StartStudy, usual_at_once
from forge_app.window import AWAITED, SHOWN, WELCOME, Window
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QMessageBox

from tests.conftest import STUDY, in_menus

if TYPE_CHECKING:
    from collections.abc import Callable

    from pytestqt.qtbot import QtBot

    from tests.conftest import Live, StandIn

# The app starts studies on a Mac and on Linux only, for now.
not_on_windows = pytest.mark.skipif(os.name == "nt", reason="decision 0034")

LAPTOP = (1280, 800)

SOON = 10_000
"""How long something may take to show, in ms, on a busy computer."""

CORES = 12
"""How many the app finds, whatever computer the tests run on."""


@pytest.fixture
def window(qtbot: QtBot, stand_in: StandIn, monkeypatch: pytest.MonkeyPatch) -> Window:
    """Return a window that takes the stand-in for forge, and looks at it often."""
    monkeypatch.setattr("forge_app.window.FOLLOW_TIME", 20)
    monkeypatch.setattr("forge_app.start.os.cpu_count", lambda: CORES)
    made = Window(stand_in.forge)
    qtbot.addWidget(made, before_close_func=let_go)
    made.show()
    qtbot.waitExposed(made)
    return made


def let_go(window: Window) -> None:
    """End what a test has left running, so that its window closes unasked."""
    if window.study is not None:
        window.study.command.stop()
        while ended(window) is None:
            time.sleep(0.01)
        window.study.over = True


def ended(window: Window) -> int | None:
    """Return the exit code of the study's command, or None while it goes on."""
    assert window.study is not None
    return window.study.command.ended()


@pytest.fixture
def answer(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], list[str]]:
    """Return what makes the user give an answer to every question from then on."""

    def give(text: str) -> list[str]:
        asked: list[str] = []

        def choose(box: QMessageBox) -> int:
            asked.append(box.text())
            next(b for b in box.buttons() if b.text() == text).click()
            return 0

        monkeypatch.setattr(QMessageBox, "exec", choose)
        return asked

    return give


@pytest.fixture
def said(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Return the messages that the window shows, as it shows them."""
    found: list[str] = []

    def read(box: QMessageBox) -> int:
        found.append(f"{box.text()}\n{box.informativeText()}")
        return 0

    monkeypatch.setattr(QMessageBox, "exec", read)
    return found


def dialog_of(window: Window, qtbot: QtBot, study: str = STUDY) -> StartStudy:
    """Ask to start a study, and return the dialog once forge has answered."""
    window.start_action.trigger()
    dialog = window.dialog
    dialog.study.setCurrentText(study)
    dialog.look()
    qtbot.waitUntil(lambda: dialog.plan is not None, timeout=SOON)
    return dialog


def start(window: Window, qtbot: QtBot) -> None:
    """Start the study, and wait until forge has begun."""
    dialog = dialog_of(window, qtbot)
    QTest.mouseClick(dialog.start, Qt.MouseButton.LeftButton)


def rows(window: Window) -> list[str]:
    """Return the list of the study's simulations."""
    return [window.list.item(row).text() for row in range(window.list.count())]


def waits_for(window: Window, qtbot: QtBot, text: str) -> None:
    """Wait until the bar at the bottom says this."""
    qtbot.waitUntil(lambda: text in window.progress.text(), timeout=SOON)


def press(window: Window, key: str) -> None:
    """Do what a key does. The window needn't be the one in front."""
    (action,) = [one for one in in_menus(window) if one.shortcut().toString() == key]
    assert action.isEnabled()
    action.trigger()


# Before it starts.


@not_on_windows
@pytest.mark.req("APP-14")
def test_it_says_how_long_a_study_should_take_before_it_starts(
    window: Window, qtbot: QtBot
) -> None:
    """A guess from the study's file, while none of its simulations has finished."""
    dialog = dialog_of(window, qtbot)
    assert dialog.question.text().endswith("?")
    dialog.at_once.setValue(1)
    assert "Simulations to run: 4 of 4." in dialog.says.text()
    assert "Packings to make: 1." in dialog.says.text()
    assert "This should take about 12 min. That's a rough guess" in dialog.says.text()
    dialog.at_once.setValue(4)
    assert "This should take about 4 min" in dialog.says.text()
    assert "%" not in dialog.says.text()


@not_on_windows
@pytest.mark.req("APP-14", "EXP-7")
@pytest.mark.parametrize(
    ("plan", "option"),
    [("stale", "--rerun-stale"), ("some-failed", "--retry-failed")],
)
def test_nothing_is_run_again_unless_asked(
    window: Window, qtbot: QtBot, stand_in: StandIn, plan: str, option: str
) -> None:
    """Neither what failed, nor what other code made; and both say how long."""
    stand_in.plans(plan)
    dialog = dialog_of(window, qtbot)
    dialog.at_once.setValue(1)
    assert not dialog.start.isEnabled()
    assert dialog.says.text().startswith("Nothing to run")
    assert option not in dialog.command.text()
    boxes = {"--rerun-stale": dialog.stale, "--retry-failed": dialog.failed}
    assert [name for name, one in boxes.items() if one.isVisible()] == [option]
    boxes[option].click()
    assert dialog.start.isEnabled()
    assert option in dialog.command.text()
    assert "This should take about 2 min" in dialog.says.text()
    assert "how long this study's took on this computer" in dialog.says.text()


@not_on_windows
@pytest.mark.req("APP-1", "APP-14", "APP-15")
@pytest.mark.parametrize("plan", ["new", "stale", "some-failed", None])
def test_the_dialog_shows_all_that_it_says(
    window: Window, qtbot: QtBot, stand_in: StandIn, plan: str | None
) -> None:
    """However much it is: no text is cut off, and it fits a laptop."""
    if plan is None:
        stand_in.refuses("One of many problems with the study's file.\n" * 5)
        window.start_action.trigger()
        dialog = window.dialog
        qtbot.waitUntil(lambda: "many problems" in dialog.says.text(), timeout=SOON)
    else:
        stand_in.plans(plan)
        dialog = dialog_of(window, qtbot)
        for box in (dialog.failed, dialog.stale):
            box.setChecked(box.isVisible())
    qtbot.waitExposed(dialog)
    for label in dialog.findChildren(QLabel):
        assert label.width() >= label.minimumSizeHint().width(), label.text()
        assert label.height() >= label.heightForWidth(label.width()), label.text()
    assert (dialog.width() <= LAPTOP[0], dialog.height() <= LAPTOP[1]) == (True, True)


@not_on_windows
@pytest.mark.req("APP-13")
def test_when_forge_cant_answer_the_dialog_says_why(
    window: Window, qtbot: QtBot, stand_in: StandIn
) -> None:
    """And looks again when the study is chosen again."""
    stand_in.refuses("docker: Cannot connect to the Docker daemon.")
    window.start_action.trigger()
    dialog = window.dialog
    qtbot.waitUntil(lambda: "Cannot connect" in dialog.says.text(), timeout=SOON)
    assert "Nothing was started" in dialog.says.text()
    assert not dialog.start.isEnabled()
    stand_in.plans("new")
    dialog.study.activated.emit(0)
    qtbot.waitUntil(dialog.start.isEnabled, timeout=SOON)


@pytest.mark.req("APP-32")
@pytest.mark.parametrize(("cores", "at_once"), [(1, 1), (2, 1), (4, 2), (12, 10)])
def test_two_cores_are_left_free(cores: int, at_once: int) -> None:
    """Though one simulation can always run."""
    assert usual_at_once(cores) == at_once


@pytest.mark.req("APP-7", "APP-13")
def test_where_it_cant_start_studies_it_says_so(
    window: Window, said: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows, for now."""
    monkeypatch.setattr(Forge, "can_start", False)
    window.start_action.trigger()
    assert "on Windows yet" in said[0]
    assert not hasattr(window, "dialog")


# While it runs.


@not_on_windows
@pytest.mark.req("APP-1")
def test_forge_gets_the_very_command_that_is_shown(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[str]
) -> None:
    """In the dialog before, and in the window from then on."""
    dialog = dialog_of(window, qtbot)
    dialog.at_once.setValue(3)
    shown = dialog.command.text()
    QTest.mouseClick(dialog.start, Qt.MouseButton.LeftButton)
    qtbot.waitUntil(lambda: stand_in.asked()[-1]["arguments"][0] == "run", timeout=SOON)
    folder, command = shown.splitlines()
    asked = stand_in.asked()[-1]
    assert shlex.split(command) == ["./forge", *asked["arguments"]]
    assert shlex.split(folder)[0] == "cd"
    assert Path(shlex.split(folder)[1]).samefile(asked["folder"])
    assert asked["arguments"] == ["run", STUDY, "--jobs", "3", "--json"]
    window.typed_action.trigger()
    assert shown in said[0]


@not_on_windows
@pytest.mark.req("APP-14")
def test_the_window_says_whats_done_and_whats_left(
    window: Window, qtbot: QtBot, stand_in: StandIn
) -> None:
    """In the bar for the study, and in the list for each simulation."""
    start(window, qtbot)
    assert window.progress.text() == "Starting forge…"
    assert not window.start_action.isEnabled()
    stand_in.go_on(2)
    waits_for(window, qtbot, "Packing the spheres: 0 of 1 done. About ")
    assert {row.split(": ")[1] for row in rows(window)} == {"waiting"}
    stand_in.go_on(5)
    waits_for(window, qtbot, "0 of 4 done, 4 running.")
    stand_in.go_on(3)
    waits_for(window, qtbot, "1 of 4 done, 1 running, 2 failed.")
    assert rows(window) == [
        "base, specimen 1: done",
        "base, specimen 2: running",
        "protocol.max_steps=1000, specimen 1: failed",
        "protocol.max_steps=1000, specimen 2: failed",
    ]
    assert "%" not in window.progress.text()
    stand_in.go_on()
    waits_for(window, qtbot, "2 of 4 done, 2 failed.")
    qtbot.waitUntil(window.start_action.isEnabled, timeout=SOON)
    assert not window.stop_action.isEnabled()


@not_on_windows
@pytest.mark.req("APP-14")
def test_the_first_specimen_shows_as_soon_as_it_can(
    window: Window, qtbot: QtBot, stand_in: StandIn, live: Live
) -> None:
    """Then goes on, like any simulation that runs."""
    snapshot = live.folder / "snapshots" / "000000000.vtp"
    kept = snapshot.read_bytes()
    snapshot.unlink()
    live = stand_in.holds(live, 0)
    start(window, qtbot)
    stand_in.go_on(6)
    qtbot.waitUntil(
        lambda: window.awaited.text() == "base, specimen 1 is being put together.",
        timeout=SOON,
    )
    assert window.pages.currentIndex() == AWAITED
    (live.folder / "snapshots" / "000000000.vtp").write_bytes(kept)
    qtbot.waitUntil(lambda: window.pages.currentIndex() == SHOWN, timeout=SOON)
    live.go_on(100)
    qtbot.waitUntil(lambda: "2 of 2, step 100" in window.place.text(), timeout=SOON)


@not_on_windows
@pytest.mark.req("APP-13", "APP-15")
def test_any_specimen_can_be_watched_with_the_keyboard(
    window: Window, qtbot: QtBot, stand_in: StandIn, live: Live
) -> None:
    """One that failed says why, and one to come that it's to come."""
    stand_in.holds(live, 0)
    start(window, qtbot)
    stand_in.go_on(6)
    qtbot.waitUntil(lambda: window.pages.currentIndex() == SHOWN, timeout=SOON)
    press(window, "Ctrl+Down")
    assert window.list.currentRow() == 1
    assert window.pages.currentIndex() == AWAITED
    assert window.awaited.text() == "base, specimen 2 hasn't started yet."
    stand_in.go_on(2)
    waits_for(window, qtbot, "1 failed")
    window.list.setCurrentRow(3)
    assert "specimen 2: failed.\n\nthe test hadn't stopped" in window.awaited.text()
    for _ in range(3):
        press(window, "Ctrl+Up")
    assert (window.list.currentRow(), window.pages.currentIndex()) == (0, SHOWN)


@not_on_windows
def test_another_simulation_can_be_opened_meanwhile(
    window: Window, qtbot: QtBot, stand_in: StandIn, run: Path
) -> None:
    """And stays, whatever the study does."""
    start(window, qtbot)
    assert window.open(run)
    stand_in.go_on(6)
    waits_for(window, qtbot, "3 running")
    assert window.list.currentRow() == -1
    assert window.pages.currentIndex() == SHOWN
    assert "Finished after 200 steps" in window.about.text()


@not_on_windows
@pytest.mark.req("APP-15")
def test_it_fits_a_laptop_with_a_study(
    window: Window, qtbot: QtBot, stand_in: StandIn, live: Live
) -> None:
    """Its list and its bar beside the simulation."""
    stand_in.holds(live, 0)
    start(window, qtbot)
    stand_in.go_on(6)
    qtbot.waitUntil(lambda: window.pages.currentIndex() == SHOWN, timeout=SOON)
    smallest = window.minimumSizeHint()
    assert smallest.width() <= LAPTOP[0]
    assert smallest.height() <= LAPTOP[1]


# Its end.


@not_on_windows
@pytest.mark.req("EXP-9")
def test_stopping_asks_then_does_as_ctrl_c_does(
    window: Window,
    qtbot: QtBot,
    stand_in: StandIn,
    answer: Callable[[str], list[str]],
) -> None:
    """And says what's missing."""
    stand_in.tells("stopped")
    start(window, qtbot)
    stand_in.go_on(2)
    waits_for(window, qtbot, "0 of 2 done, 1 running")
    asked = answer("Go on")
    window.stop_action.trigger()
    assert asked == ["Stop the study?"]
    assert window.stop_action.isEnabled()
    answer("Stop")
    window.stop_button.click()
    assert window.progress.text().startswith("Stopping")
    waits_for(window, qtbot, "Stopped. 0 of 2 done, 2 stopped.")
    assert rows(window) == ["base, specimen 1: stopped", "base, specimen 2: stopped"]
    assert window.start_action.isEnabled()


@not_on_windows
def test_stopping_waits_until_forge_can_be_told(
    window: Window,
    qtbot: QtBot,
    stand_in: StandIn,
    answer: Callable[[str], list[str]],
) -> None:
    """Docker takes a moment to start it, and would lose the signal."""
    stand_in.tells("stopped")
    start(window, qtbot)
    answer("Stop")
    window.stop_action.trigger()
    qtbot.wait(200)
    assert window.progress.text() == "Stopping…"
    assert ended(window) is None
    stand_in.go_on()
    waits_for(window, qtbot, "Stopped. 0 of 2 done, 2 stopped.")
    assert window.awaited.text() == "No specimen was tested."


@not_on_windows
@pytest.mark.req("APP-12", "APP-31")
def test_a_study_can_finish_without_the_window(
    window: Window,
    qtbot: QtBot,
    stand_in: StandIn,
    answer: Callable[[str], list[str]],
) -> None:
    """If the user says so as they close it."""
    start(window, qtbot)
    stand_in.go_on(2)
    waits_for(window, qtbot, "Packing")
    asked = answer("Cancel")
    assert not window.close()
    assert window.isVisible()
    answer("Let it finish")
    assert window.close()
    assert asked == ["A study is still running."]
    assert ended(window) is None
    stand_in.go_on(9)
    qtbot.waitUntil(lambda: ended(window) == 1, timeout=SOON)
    assert window.study is not None
    assert len(window.study.command.new_lines()) == 11 - 2


@not_on_windows
@pytest.mark.req("APP-12")
def test_the_window_closes_once_forge_has_stopped(
    window: Window,
    qtbot: QtBot,
    stand_in: StandIn,
    answer: Callable[[str], list[str]],
) -> None:
    """If the user would rather stop the study."""
    stand_in.tells("stopped")
    start(window, qtbot)
    stand_in.go_on(2)
    waits_for(window, qtbot, "1 running")
    asked = answer("Stop it")
    assert not window.close()
    assert not window.close()
    qtbot.waitUntil(lambda: not window.isVisible(), timeout=SOON)
    assert asked == ["A study is still running."]
    assert ended(window) == 128 + signal.SIGTERM


STARTS_THEN_WAITS = """
import sys, time
from pathlib import Path
from forge_app.commands import Forge
command = Forge(Path(sys.argv[1]), tuple(sys.argv[2:])).start("run", "a-study")
print(command._process.pid, flush=True)
time.sleep(60)
"""


@pytest.mark.req("APP-12", "APP-31")
def test_a_study_goes_on_if_the_app_is_killed(stand_in: StandIn, qtbot: QtBot) -> None:
    """With all that it was started from: the stand-in still answers."""
    # Not by the marker, which mypy can't read: Windows has no killpg.
    if sys.platform == "win32":
        pytest.skip("decision 0034")
    line = [sys.executable, "-c", STARTS_THEN_WAITS]
    app = subprocess.Popen(  # noqa: S603 - the app's own code, and the stand-in
        [*line, str(stand_in.folder), *stand_in.forge.program],
        cwd=Path(__file__).parents[1],
        stdout=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    assert app.stdout is not None
    forge = int(app.stdout.readline())
    os.killpg(app.pid, signal.SIGKILL)
    app.wait()
    app.stdout.close()
    os.kill(forge, 0)
    stand_in.go_on(11)

    def gone() -> bool:
        try:
            os.kill(forge, 0)
        except ProcessLookupError:
            return True
        return False

    qtbot.waitUntil(gone, timeout=SOON)


@not_on_windows
@pytest.mark.req("APP-13")
def test_a_study_cut_short_says_what_went_wrong(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[str]
) -> None:
    """Without making up what became of its simulations."""
    start(window, qtbot)
    stand_in.go_on(5)
    waits_for(window, qtbot, "2 running")
    stand_in.dies("error waiting for container: unexpected EOF")
    qtbot.waitUntil(lambda: bool(said), timeout=SOON)
    assert "forge stopped before the study's end (exit code 1)" in said[0]
    assert "unexpected EOF" in said[0]
    assert "The simulations that finished are kept." in said[0]
    assert "2 not started, 2 not known" in window.progress.text()
    assert window.start_action.isEnabled()
    assert len(said) == 1


@not_on_windows
@pytest.mark.req("APP-13")
def test_a_study_that_never_starts_says_why(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[str]
) -> None:
    """And can be started again, with nothing left of the first."""
    stand_in.dies("forge: the data store is full")
    start(window, qtbot)
    qtbot.waitUntil(lambda: bool(said), timeout=SOON)
    assert "couldn't be started (exit code 1): the data store is full" in said[0]
    assert window.progress.text() == "It didn't start."
    assert window.pages.currentIndex() == AWAITED
    first = window.study
    assert first is not None
    assert first.command.errors.exists()
    (stand_in.told / "die.txt").unlink()
    start(window, qtbot)
    stand_in.go_on(2)
    waits_for(window, qtbot, "Packing")
    assert not first.command.errors.exists()


@not_on_windows
@pytest.mark.req("APP-13", "ARCH-11")
def test_events_that_cant_be_read_are_said_once(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[str]
) -> None:
    """And the study goes on."""
    path = stand_in.told / "events.jsonl"
    path.write_text(path.read_text("utf-8").replace("run-events/1", "run-events/9"))
    start(window, qtbot)
    stand_in.go_on(3)
    qtbot.waitUntil(lambda: bool(said), timeout=SOON)
    assert "run-events/9" in said[0]
    stand_in.go_on(8)
    qtbot.waitUntil(window.start_action.isEnabled, timeout=SOON)
    assert sum("can't read forge's answer" in one for one in said) == 1


HALF_THEN_THE_REST = """
import pathlib, time
print("one\\ntw", end="", flush=True)
pathlib.Path("half").touch()
while not pathlib.Path("go").exists():
    time.sleep(0.01)
print("o\\nthree")
"""


def test_a_line_is_read_once_its_whole(tmp_path: Path, qtbot: QtBot) -> None:
    """Since forge may be half way through writing it."""
    command = Command((sys.executable, "-c", HALF_THEN_THE_REST), tmp_path)
    qtbot.waitUntil((tmp_path / "half").exists, timeout=SOON)
    assert command.new_lines() == ["one"]
    assert command.new_lines() == []
    (tmp_path / "go").touch()
    qtbot.waitUntil(lambda: command.ended() == 0, timeout=SOON)
    assert command.new_lines() == ["two", "three"]
    command.forget()


def test_a_folder_without_studies_says_so(stand_in: StandIn, qtbot: QtBot) -> None:
    """Rather than offer nothing."""
    empty = stand_in.folder / "empty"
    empty.mkdir()
    dialog = StartStudy(Forge(empty, stand_in.forge.program))
    qtbot.addWidget(dialog)
    assert "There's no study in" in dialog.says.text()
    assert not dialog.start.isEnabled()
    assert stand_in.asked() == []


def test_a_window_without_a_study_just_closes(window: Window) -> None:
    """Without a question."""
    assert window.pages.currentIndex() == WELCOME
    assert window.close()
