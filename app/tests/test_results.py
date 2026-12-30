# SPDX-License-Identifier: MIT
"""A study's results: reading them, the page that shows them, and the way there.

What forge answers is what a real one did (tests/examples/study-results/). The page's
own tests need no forge, so they also run where the app can't start one.
"""

from __future__ import annotations

import json
import os
from typing import TYPE_CHECKING

import pytest
from forge_app.colours import DARK, LIGHT
from forge_app.commands import Forge
from forge_app.errors import CantOpenError
from forge_app.results import read_results
from forge_app.results_page import HINT, ResultsPage
from forge_app.units import scattered
from forge_app.window import AWAITED, RESULTS, SHOWN, Window
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QWidget

from tests.conftest import REPO, STUDY, in_menus, make_curves, results_example

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from forge_app.colours import Theme
    from forge_app.results import Results
    from PySide6.QtWidgets import QTreeWidgetItem
    from pytestqt.qtbot import QtBot

    from tests.conftest import StandIn

not_on_windows = pytest.mark.skipif(os.name == "nt", reason="decision 0034")

LAPTOP = (1280, 800)

SOON = 10_000
"""How long something may take to show, in ms, on a busy computer."""

QUESTION = "Does it matter?"


# Reading them.


@pytest.fixture
def read(tmp_path: Path, tests: Path) -> Callable[[str], Results]:
    """Return what reads an answer, once each of its simulations has a curve."""

    def reading(answer: str) -> Results:
        make_curves(answer, tmp_path / "runs")
        return read_results(answer, tmp_path / "runs", tests)

    return reading


@pytest.mark.req("APP-1", "APP-8")
def test_the_values_are_forges_in_the_tests_units(
    read: Callable[[str], Results],
) -> None:
    """None is computed here: each is what forge gave, in another unit."""
    answer = json.loads(results_example("complete"))
    found = read(json.dumps(answer))
    assert found.test == "Uniaxial compression"
    worth = {"peak_stress": 1e6, "strain_at_peak": 0.01, "elastic_modulus": 1e9}
    assert {one.name: one.worth for one in found.quantities} == worth
    for told, shown in zip(answer["variations"], found.variations, strict=True):
        assert told["name"] == shown.name
        values = [run["values"] for run in told["runs"]]
        for one, other in zip(
            (*values, told["mean"], told["std"]),
            (*(one.values for one in shown.specimens), shown.mean, shown.deviation),
            strict=True,
        ):
            assert other == pytest.approx({k: one[k] / worth[k] for k in one})


@pytest.mark.req("APP-8")
def test_another_kind_of_test_has_its_own_results(tmp_path: Path) -> None:
    """One that the app has never heard of: forge's example of bending."""
    others = REPO / "tests" / "examples" / "test-plugins" / "1"
    values = {"bending_strength": 1.2e6}
    run = {"replicate": 1, "run_id": "a" * 64, "state": "done", "values": values}
    variation = {"name": "base", "label": "Base", "runs": [run], "mean": values}
    answer = {
        "format": "study-results/1",
        "study": "bending",
        "test": "three-point-bending",
        "results_id": "b" * 64,
        "variations": [variation],
    }
    folder = tmp_path / ("a" * 64)
    folder.mkdir()
    (folder / "series.csv").write_text(
        "step,time,deflection,force\n0,0.0,0.0,0.0\n100,1e-5,-1e-5,-120.0\n"
    )
    found = read_results(json.dumps(answer), tmp_path, others)
    assert found.test == "Three-point bending"
    assert "bending_strength" in {one.name for one in found.quantities}
    curve = found.variations[0].specimens[0].curve
    assert curve is not None
    assert {curve.x.label, curve.y.label} == {"Deflection", "Force"}


@pytest.mark.req("APP-13", "APP-30")
@pytest.mark.parametrize("fault", ["another format", "no curve", "another result"])
def test_results_that_cant_be_read_get_their_three_answers(
    tmp_path: Path, tests: Path, fault: str
) -> None:
    """What happened, what it means, and what to do."""
    answer = json.loads(results_example("complete"))
    make_curves(json.dumps(answer), tmp_path)
    first = answer["variations"][0]
    if fault == "another format":
        answer["format"] = "study-results/2"
    elif fault == "no curve":
        (tmp_path / first["runs"][0]["run_id"] / "series.csv").unlink()
    else:
        first["mean"]["another"] = 1.0
    with pytest.raises(CantOpenError) as caught:
        read_results(json.dumps(answer), tmp_path, tests)
    assert all((caught.value.what, caught.value.means, caught.value.then))


@pytest.mark.parametrize(
    ("mean", "deviation", "shown"),
    [
        (7.0518, 0.3713, "7.05 ± 0.37"),
        (0.5417, 0.0571, "0.542 ± 0.057"),
        (1234.5, 12.3, "1,234 ± 12"),
        (1.924, 0.0042, "1.924 ± 0.004"),
        (100.0, 0.0, "100 ± 0"),
        (6.5585, None, "6.56, no scatter"),
    ],
)
def test_a_mean_is_written_to_the_decimal_of_its_scatter(
    mean: float, deviation: float | None, shown: str
) -> None:
    """Both to the same one, so that neither says more than the other."""
    assert scattered(mean, deviation) == shown


# The page.


@pytest.fixture
def around(qtbot: QtBot) -> QWidget:
    """Return a window to put the page in.

    One of the page's own could be no larger than the screen.
    """
    made = QWidget()
    made.resize(640, 480)
    qtbot.addWidget(made)
    return made


@pytest.fixture
def page(qtbot: QtBot, around: QWidget) -> ResultsPage:
    """Return the page, without results, at a laptop's size."""
    made = ResultsPage(around)
    made.set_theme(LIGHT)
    made.resize(*LAPTOP)
    with qtbot.waitExposed(around):
        around.show()
    return made


@pytest.fixture
def complete(page: ResultsPage, read: Callable[[str], Results]) -> ResultsPage:
    """Return the page with three variations of four specimens, all done."""
    page.show_results(read(results_example("complete")), QUESTION)
    return page


def table(page: ResultsPage) -> list[list[str]]:
    """Return the texts of the table: the variations, each with its specimens."""

    def texts(item: QTreeWidgetItem) -> list[str]:
        return [item.text(column) for column in range(page.table.columnCount())]

    found = []
    for row in range(page.table.topLevelItemCount()):
        item = page.table.topLevelItem(row)
        assert item is not None
        found.append(texts(item))
        for below in range(item.childCount()):
            inner = item.child(below)
            assert inner is not None
            found.append(texts(inner))
    return found


def choose(page: ResultsPage, variation: int, specimen: int | None = None) -> None:
    """Choose a row of the table."""
    item = page.table.topLevelItem(variation)
    if item is not None and specimen is not None:
        item = item.child(specimen)
    assert item is not None
    page.table.setCurrentItem(item)


def point(page: ResultsPage, place: QPoint | None) -> None:
    """Move the mouse to a place in the picture, or out of it.

    Without Qt's own help, which would move the computer's pointer. That one may be
    over the window too: what it does shows at the next event, not before.
    """
    if place is None:
        page.curves.leaveEvent(QEvent(QEvent.Type.Leave))
        return
    none = Qt.MouseButton.NoButton
    page.curves.mouseMoveEvent(
        QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(place),
            QPointF(page.curves.mapToGlobal(place)),
            none,
            none,
            Qt.KeyboardModifier.NoModifier,
        )
    )


def looks(page: ResultsPage, mouse: QPoint | None = None) -> list[tuple[str, int]]:
    """Return each curve's colour and thickness, with the mouse at a place or away."""
    point(page, mouse)
    pens = [line.opts["pen"] for line in page.curves.getPlotItem().listDataItems()]
    return [(pen.color().name(), pen.width()) for pen in pens]


def peak(page: ResultsPage, number: int, *, off: int = 0) -> QPoint:
    """Return where a curve's peak is on the screen, or a place above it."""
    box = page.curves.getPlotItem().getViewBox()
    place = page.curves.mapFromScene(box.mapViewToScene(QPointF(0.5, number + 1)))
    return QPoint(place.x(), place.y() - off)


@pytest.mark.req("APP-8", "APP-11")
def test_the_page_shows_each_variation_and_each_specimen(complete: ResultsPage) -> None:
    """Named and measured as the test says, with what ± means in words."""
    assert complete.title.text() == f"{STUDY}: results"
    assert complete.about.text() == (
        f"{QUESTION}\nUniaxial compression. 12 of 12 specimens done."
        " Each mean is given ± the standard deviation."
    )
    header = complete.table.headerItem()
    assert header is not None
    assert [header.text(column) for column in range(5)] == [
        *("Variation", "Specimens"),
        *("Compressive strength (MPa)", "Strain at the peak (%)", "Stiffness (GPa)"),
    ]
    rows = table(complete)
    assert rows[0] == ["Base", "4", "7.05 ± 0.37", "0.542 ± 0.057", "1.92 ± 0.06"]
    assert rows[1] == ["Specimen 1", "done", "6.56", "0.495", "1.99"]
    assert [row[0] for row in rows[::5]] == [
        *("Base", "Cracking strain 0.03 %", "Ductility 4")
    ]
    # The whole label, should the column cut it short, and what a study's file says.
    second = complete.table.topLevelItem(1)
    assert second is not None
    assert second.toolTip(0) == (
        "Cracking strain 0.03 %\n\nIn forge: material.eps_crack_onset=0.0003"
    )
    assert complete.halves.isVisible()
    assert not complete.start.isVisible()


@pytest.mark.req("APP-11")
def test_what_has_no_results_is_said(
    page: ResultsPage, read: Callable[[str], Results]
) -> None:
    """In words, for the study, each variation and each specimen."""
    page.show_results(read(results_example("some-left-out")), QUESTION)
    assert "3 of 6 specimens done." in page.about.text()
    assert "Not in these results: 1 failed, 2 not done yet." in page.about.text()
    rows = table(page)
    assert [row[:3] for row in rows[3:]] == [
        ["Step limit 20,000", "1 of 2", "6.56, no scatter"],
        ["Specimen 1", "done", "6.56"],
        ["Specimen 2", "failed", ""],
        ["Damping 0.2", "0 of 2", "none"],
        ["Specimen 1", "not done yet", ""],
        ["Specimen 2", "not done yet", ""],
    ]
    assert page.start.isVisible()
    opened: list[str] = []
    page.opened.connect(opened.append)
    choose(page, 1, 1)
    page.open_chosen()
    assert opened == []
    assert page.under.text() == "This specimen is failed."


@pytest.mark.req("APP-11", "APP-23")
def test_a_study_from_an_earlier_forge_says_so(
    page: ResultsPage, read: Callable[[str], Results]
) -> None:
    """And offers to run it again, instead of an empty picture."""
    page.show_results(read(results_example("stale")), QUESTION)
    assert not page.halves.isVisible()
    assert "An earlier version of forge made 12" in page.nothing.text()
    assert "They aren't wrong" in page.nothing.text()
    assert page.start.isVisible()


@pytest.mark.parametrize("theme", [LIGHT, DARK])
def test_what_is_chosen_comes_to_the_front(complete: ResultsPage, theme: Theme) -> None:
    """A variation, then one specimen, then all alike again."""
    complete.set_theme(theme)
    blue, orange, green = theme.series[:3]
    alike = [(blue, 2)] * 4 + [(orange, 2)] * 4 + [(green, 2)] * 4
    grey = (theme.axis, 1)
    assert looks(complete) == alike
    choose(complete, 1)
    assert looks(complete) == [grey] * 4 + [(orange, 2)] * 4 + [grey] * 4
    choose(complete, 2, 1)
    assert looks(complete) == [grey] * 9 + [(green, 2)] + [grey] * 2
    complete.show_all_alike()
    assert looks(complete) == alike


@pytest.mark.parametrize("variations", [8, 9])
def test_no_two_variations_share_a_colour(
    page: ResultsPage, read: Callable[[str], Results], variations: int
) -> None:
    """With more than there are colours, only the one that's chosen has one."""
    answer = json.loads(results_example("complete"))
    first = answer["variations"][0]
    answer["variations"] = [
        {
            **first,
            "name": f"variation {number}",
            "runs": [
                {**run, "run_id": f"{number}{run['replicate']}" * 32}
                for run in first["runs"]
            ],
        }
        for number in range(variations)
    ]
    page.show_results(read(json.dumps(answer)), QUESTION)
    colours = [colour for colour, _ in looks(page)][::4]
    rows = [page.table.topLevelItem(row) for row in range(variations)]
    keys = [row is not None and not row.icon(0).isNull() for row in rows]
    if variations == len(LIGHT.series):
        assert colours == list(LIGHT.series)
        assert all(keys)
        return
    assert set(colours) == {LIGHT.second_ink}
    assert not any(keys)
    choose(page, 8)
    assert [colour for colour, _ in looks(page)][::4] == [LIGHT.axis] * 8 + [LIGHT.line]


@pytest.mark.req("APP-15")
def test_a_curve_says_whose_it_is_and_opens_its_specimen(complete: ResultsPage) -> None:
    """The nearest to the mouse, if one is near."""
    opened: list[str] = []
    complete.opened.connect(opened.append)
    curves = complete.curves
    sixth = json.loads(results_example("complete"))["variations"][1]["runs"][1]
    near = peak(complete, 5, off=3)
    assert looks(complete, near)[5] == (LIGHT.ink, 2)
    assert complete.under.text().startswith(
        "Cracking strain 0.03 %, specimen 2    Compressive strength: "
    )
    QTest.mouseClick(curves.viewport(), Qt.MouseButton.RightButton, pos=near)
    assert opened == []
    QTest.mouseClick(curves.viewport(), Qt.MouseButton.LeftButton, pos=near)
    assert opened == [sixth["run_id"]]
    # In the picture, but well above every curve.
    box = curves.getPlotItem().getViewBox()
    far = curves.mapFromScene(box.mapViewToScene(QPointF(0.05, 8.0)))
    for away in (far, None):
        point(complete, near)
        assert looks(complete, away)[5] == (LIGHT.series[1], 2)
        assert complete.under.text() == HINT


@pytest.mark.req("APP-15")
def test_between_two_rows_the_curve_counts_too(complete: ResultsPage) -> None:
    """Its rows can be far apart on the screen."""
    curves = complete.curves
    box = curves.getPlotItem().getViewBox()
    # A quarter of the way along the highest curve: half as high, and far from a row.
    halfway = box.mapViewToScene(QPointF(0.25, 6.0))
    assert curves.nearest(halfway) == len(looks(complete)) - 1


def seen(page: ResultsPage, row: QTreeWidgetItem | None) -> bool:
    """Return whether a row of the table shows, whole."""
    assert row is not None
    place = page.table.visualItemRect(row)
    return place.isValid() and page.table.viewport().rect().contains(place)


@pytest.mark.parametrize("height", [500, 600, LAPTOP[1]])
def test_a_study_with_one_variation_lists_its_specimens(
    page: ResultsPage, read: Callable[[str], Results], height: int
) -> None:
    """At once: there's nothing else to compare. In a small window too."""
    page.resize(LAPTOP[0], height)
    answer = json.loads(results_example("complete"))
    answer["variations"] = answer["variations"][:1]
    page.show_results(read(json.dumps(answer)), QUESTION)
    only = page.table.topLevelItem(0)
    assert only is not None
    assert [seen(page, only.child(number)) for number in range(4)] == [True] * 4


def test_the_table_stays_as_high_as_the_user_makes_it(complete: ResultsPage) -> None:
    """Until then, a window that grows gives it the room that it lacked."""
    last = complete.table.topLevelItem(2)
    complete.resize(LAPTOP[0], complete.minimumSizeHint().height())
    choose(complete, 0)
    complete.open_chosen()
    assert not seen(complete, last)
    complete.resize(*LAPTOP)
    assert seen(complete, last)
    complete.halves.moveSplitter(complete.halves.height(), 1)
    chosen = complete.table.height()
    assert not seen(complete, last)
    complete.resize(LAPTOP[0], LAPTOP[1] + 50)
    choose(complete, 1)
    complete.open_chosen()
    assert complete.table.height() == chosen


@pytest.mark.req("APP-15")
def test_the_page_fits_a_laptop(
    page: ResultsPage, read: Callable[[str], Results]
) -> None:
    """With long names, and with room for the curves and for the table's rows."""
    answer = json.loads(results_example("complete"))
    for variation in answer["variations"]:
        variation["label"] = "A very long name indeed 0.000123 kg/m³, " * 4
    page.show_results(read(json.dumps(answer)), "Is this a long question? " * 12)
    choose(page, 0)
    page.open_chosen()
    QApplication.processEvents()
    before = page.curves.size()
    point(page, peak(page, 5))
    assert "specimen 2" in page.under.text()
    QApplication.processEvents()
    assert page.curves.size() == before
    needed = page.minimumSizeHint()
    assert (needed.width() <= LAPTOP[0], needed.height() <= LAPTOP[1]) == (True, True)
    for label in page.findChildren(QLabel):
        if label.isVisible():
            assert label.height() >= label.heightForWidth(label.width()), label.text()
    assert seen(page, page.table.topLevelItem(2))
    assert page.curves.height() > page.table.height()


# The way there.


@pytest.fixture
def window(qtbot: QtBot, stand_in: StandIn, monkeypatch: pytest.MonkeyPatch) -> Window:
    """Return a window that takes the stand-in for forge, which has results."""
    stand_in.finds("complete")
    monkeypatch.setattr("forge_app.window.FOLLOW_TIME", 20)
    made = Window(stand_in.forge)
    qtbot.addWidget(made, before_close_func=_end_study)
    with qtbot.waitExposed(made):
        made.show()
    return made


def _end_study(window: Window) -> None:
    """End what a test has left running, so that its window closes unasked."""
    if window.study is not None and not window.study.over:
        window.study.command.stop()
        window.study.over = True


@pytest.fixture
def said(monkeypatch: pytest.MonkeyPatch) -> list[QMessageBox]:
    """Return the messages that the window shows. Each is closed at once."""
    found: list[QMessageBox] = []

    def read(box: QMessageBox) -> int:
        found.append(box)
        return 0

    monkeypatch.setattr(QMessageBox, "exec", read)
    return found


def asked_for_results(stand_in: StandIn) -> list[list[str]]:
    """Return each command for results that forge was given."""
    commands = [one["arguments"] for one in stand_in.asked()]
    return [command for command in commands if command[0] == "results"]


def ask(window: Window, study: str = STUDY) -> None:
    """Choose a study's results in the dialog."""
    window.choose_results_action.trigger()
    window.dialog_for_results.study.setCurrentText(study)
    window.dialog_for_results.show_them.click()


def shows(window: Window, qtbot: QtBot, page: int) -> None:
    """Wait until the window shows a page."""
    qtbot.waitUntil(lambda: window.pages.currentIndex() == page, timeout=SOON)


def press(window: Window, key: str) -> None:
    """Do what a key does. The window needn't be the one in front."""
    (action,) = [one for one in in_menus(window) if one.shortcut().toString() == key]
    assert action.isEnabled(), key
    action.trigger()


def run_the_study(window: Window, qtbot: QtBot, stand_in: StandIn) -> None:
    """Start the study in the window, and let it end."""
    window.start_action.trigger()
    dialog = window.dialog
    dialog.study.setCurrentText(STUDY)
    dialog.look()
    qtbot.waitUntil(dialog.start.isEnabled, timeout=SOON)
    dialog.start.click()
    stand_in.go_on(11)
    qtbot.waitUntil(window.start_action.isEnabled, timeout=SOON)


def test_the_page_takes_the_windows_colours(
    window: Window, read: Callable[[str], Results]
) -> None:
    """When the computer goes from light to dark, or back."""
    window.results.show_results(read(results_example("complete")), QUESTION)
    for theme in (DARK, LIGHT):
        window.use_theme(theme)
        assert looks(window.results)[0] == (theme.series[0], 2)


@not_on_windows
@pytest.mark.req("APP-1", "APP-15")
def test_a_studys_results_can_be_opened_with_the_keyboard(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[QMessageBox]
) -> None:
    """Then one of its specimens, and back; and the command that does the same."""
    ask(window)
    typed = window.dialog_for_results.command.text()
    assert window.awaited.text() == f"Working out the results of {STUDY}…"
    shows(window, qtbot, RESULTS)
    assert stand_in.asked()[-1]["arguments"] == ["results", STUDY, "--json"]
    assert typed.splitlines()[1] == f"./forge results {STUDY} --json"
    press(window, "Ctrl+K")
    assert [box.informativeText() for box in said] == [typed]
    choose(window.results, 1, 2)
    press(window, "Ctrl+Return")
    assert window.pages.currentIndex() == SHOWN
    third = json.loads(results_example("complete"))["variations"][1]["runs"][2]
    assert f"Simulation {third['run_id'][:12]}." in window.about.text()
    assert window.back_button.isVisible()
    asked = len(stand_in.asked())
    press(window, "Ctrl+R")
    assert window.pages.currentIndex() == RESULTS
    assert len(stand_in.asked()) == asked
    press(window, "Ctrl+0")
    assert not window.results.table.selectedItems()


@not_on_windows
def test_a_study_that_has_ended_shows_its_results(
    window: Window, qtbot: QtBot, stand_in: StandIn
) -> None:
    """And once it was started again, forge is asked for them again."""
    assert not window.results_action.isEnabled()
    run_the_study(window, qtbot, stand_in)
    for _ in range(2):
        window.results_button.click()
        shows(window, qtbot, RESULTS)
    once = [["results", STUDY, "--json"]]
    assert asked_for_results(stand_in) == once
    run_the_study(window, qtbot, stand_in)
    assert not window.back_button.isVisible()
    window.results_button.click()
    shows(window, qtbot, RESULTS)
    assert asked_for_results(stand_in) == once * 2


@not_on_windows
@pytest.mark.req("APP-14")
def test_whats_missing_can_be_run_from_the_page(
    window: Window, qtbot: QtBot, stand_in: StandIn
) -> None:
    """The dialog opens with that study, and starts nothing by itself."""
    stand_in.finds("stale")
    ask(window)
    shows(window, qtbot, RESULTS)
    window.results.start.click()
    assert window.dialog.study.currentText() == STUDY
    assert "run" not in [one["arguments"][0] for one in stand_in.asked()]
    window.dialog.reject()


@not_on_windows
@pytest.mark.req("APP-14")
def test_a_study_that_runs_doesnt_disturb_anothers_results(
    window: Window, qtbot: QtBot, stand_in: StandIn
) -> None:
    """Its bar goes on, its results can't be asked for yet, and the page stays."""
    window.start_action.trigger()
    dialog = window.dialog
    dialog.study.setCurrentText(STUDY)
    dialog.look()
    qtbot.waitUntil(dialog.start.isEnabled, timeout=SOON)
    dialog.start.click()
    ask(window)
    shows(window, qtbot, RESULTS)
    assert not window.results_button.isEnabled()
    assert not window.results.start.isEnabled()
    stand_in.go_on(7)
    qtbot.waitUntil(lambda: "4 running" in window.progress.text(), timeout=SOON)
    assert window.pages.currentIndex() == RESULTS
    stand_in.go_on(4)
    qtbot.waitUntil(window.results_button.isEnabled, timeout=SOON)
    assert window.pages.currentIndex() == RESULTS


@not_on_windows
def test_results_that_come_too_late_dont_take_over(
    window: Window, qtbot: QtBot, stand_in: StandIn, run: Path
) -> None:
    """The user has opened a simulation meanwhile."""
    hold = stand_in.holds_back()
    ask(window)
    assert window.open(run)
    hold.unlink()
    qtbot.wait(500)
    assert window.pages.currentIndex() == SHOWN


@not_on_windows
@pytest.mark.req("APP-13")
def test_when_forge_cant_give_results_the_window_says_why(
    window: Window, qtbot: QtBot, stand_in: StandIn, said: list[QMessageBox]
) -> None:
    """In forge's words, with the log at hand. They can be asked for again."""
    stand_in.refuses("forge: docker: Cannot connect to the Docker daemon.")
    ask(window)
    qtbot.waitUntil(lambda: bool(said), timeout=SOON)
    (box,) = said
    assert box.text() == "docker: Cannot connect to the Docker daemon."
    assert "Show the log" in [button.text() for button in box.buttons()]
    assert window.pages.currentIndex() == AWAITED
    assert window.awaited.text() == f"The results of {STUDY} can't be shown."
    stand_in.finds_again()
    ask(window)
    shows(window, qtbot, RESULTS)


@pytest.mark.req("APP-7", "APP-13")
def test_where_it_cant_open_results_it_says_so(
    window: Window, said: list[QMessageBox], monkeypatch: pytest.MonkeyPatch
) -> None:
    """On Windows, for now."""
    monkeypatch.setattr(Forge, "can_start", False)
    window.choose_results_action.trigger()
    assert "on Windows yet" in said[0].text()
    assert window.pages.currentIndex() not in {AWAITED, RESULTS}
