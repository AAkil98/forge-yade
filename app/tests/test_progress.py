# SPDX-License-Identifier: MIT
"""What's done, what's left and how long it takes, from forge's own answers."""

from __future__ import annotations

import json

import pytest
from forge_app.errors import CantOpenError
from forge_app.progress import Item, Plan, Progress, Time, needed

from tests.conftest import ANSWERS

DAY = 86400.0


def plan(name: str) -> Plan:
    """Return one of the plans that a real forge printed."""
    return Plan((ANSWERS / "plan" / "1" / f"{name}.json").read_text("utf-8"))


def events(name: str) -> list[str]:
    """Return the events of a real study."""
    path = ANSWERS / "run-events" / "1" / f"{name}.jsonl"
    return path.read_text("utf-8").splitlines()


class Clock:
    """A clock that the test sets."""

    now = 0.0

    def __call__(self) -> float:
        """Return the time, in s."""
        return self.now


@pytest.mark.req("APP-14")
@pytest.mark.parametrize(
    ("seconds", "said"),
    [
        (0, "less than a minute"),
        (59, "less than a minute"),
        (60, "about 1 min"),
        (61, "about 2 min"),
        (3600, "about 60 min"),
        (3601, "about 1 h 10 min"),
        (7200, "about 2 h"),
        (DAY, "about 24 h"),
    ],
)
def test_a_time_is_said_as_roughly_as_its_known(seconds: float, said: str) -> None:
    """Rounded up, since a study that ends early disappoints nobody."""
    assert str(Time(seconds, guess=False)) == said


@pytest.mark.req("APP-14")
def test_simulations_side_by_side_take_as_long_as_the_last() -> None:
    """Each starts once there's room for it."""
    runs = [Item(str(i), "", expected) for i, expected in enumerate((30, 10, 10, 10))]
    study = plan("new")
    assert needed(study, [], runs, 1) == Time(60, guess=False)
    assert needed(study, [], runs, 2) == Time(30, guess=False)
    assert needed(study, [], runs, 9) == Time(30, guess=False)
    assert needed(study, [Item("p", "", 5.0)], runs, 9) == Time(35, guess=False)


@pytest.mark.req("APP-14")
def test_without_finished_ones_the_studys_file_gives_a_guess() -> None:
    """Its core time, shared between its runs."""
    study = plan("new")
    packings, runs = study.chosen(failed=False, stale=False)
    assert (len(packings), len(runs)) == (1, 4)
    time = needed(study, packings, runs, 1)
    assert time.guess
    assert time.seconds == pytest.approx(700 + 15.86, abs=0.01)


def test_only_what_is_asked_for_is_chosen() -> None:
    """What failed, or is stale, is left alone otherwise."""
    failed, stale = plan("some-failed"), plan("stale")
    assert failed.chosen(failed=False, stale=True) == ([], [])
    packings, runs = failed.chosen(failed=True, stale=False)
    assert (len(packings), len(runs)) == (0, 2)
    assert stale.chosen(failed=True, stale=False) == ([], [])
    packings, runs = stale.chosen(failed=False, stale=True)
    assert (len(packings), len(runs)) == (3, 3)


@pytest.mark.req("APP-14")
def test_a_study_says_whats_done_and_whats_left() -> None:
    """From its first event to its last."""
    clock = Clock()
    progress = Progress(plan("new"), 4, clock)
    said = [progress.summary()]
    for number, line in enumerate(events("some-fail")):
        clock.now = 10.0 * number
        progress.tell(line)
        said.append(progress.summary())
    guess = "left, a rough guess"
    assert said == [
        "Starting forge…",
        *[f"Packing the spheres: 0 of 1 done. About 4 min {guess}"] * 2,
        f"0 of 4 done. About 3 min {guess}",
        *[f"0 of 4 done, {i} running. About 3 min {guess}" for i in (1, 2, 3, 4)],
        f"0 of 4 done, 3 running, 1 failed. About 3 min {guess}",
        f"0 of 4 done, 2 running, 2 failed. About 3 min {guess}",
        "1 of 4 done, 1 running, 2 failed. Less than a minute left",
        "2 of 4 done, 2 failed",
    ]
    assert progress.end()
    assert [item.name for item in progress.runs] == [
        "base, specimen 1",
        "base, specimen 2",
        "protocol.max_steps=1000, specimen 1",
        "protocol.max_steps=1000, specimen 2",
    ]
    assert "max_steps" in progress.runs[2].why


@pytest.mark.req("APP-14")
def test_one_that_takes_longer_than_expected_is_said_to() -> None:
    """Rather than that it's nearly done, which nobody knows."""
    clock = Clock()
    progress = Progress(plan("new"), 4, clock)
    for line in events("some-fail")[:7]:
        progress.tell(line)
    clock.now = 174.0
    assert "Less than a minute left" in progress.summary()
    clock.now = 176.0
    said = "0 of 4 done, 4 running. This takes longer than expected"
    assert progress.summary() == said


@pytest.mark.req("APP-14")
def test_what_forge_never_told_the_end_of_isnt_made_up() -> None:
    """It may go on in its container, though forge's command is gone."""
    progress = Progress(plan("new"), 1)
    assert not progress.end()
    for line in events("some-fail")[:4]:
        progress.tell(line)
    assert not progress.end()
    assert progress.summary() == "0 of 4 done, 3 not started, 1 not known"


@pytest.mark.req("APP-13", "APP-30", "ARCH-11")
@pytest.mark.parametrize("answer", ['{"format": "plan/2"}', "[]", "{}", "docker: no"])
def test_an_answer_in_another_format_is_refused(answer: str) -> None:
    """Whatever it is."""
    with pytest.raises(CantOpenError, match="can't read forge's answer"):
        Plan(answer)
    with pytest.raises(CantOpenError, match="can't read forge's answer"):
        Progress(plan("new"), 1).tell(answer)


@pytest.mark.req("APP-13")
def test_a_study_changed_since_it_was_planned_is_said_to_be() -> None:
    """Its simulations have other IDs than those that the app was told."""
    first = json.loads(events("stopped")[0])
    first["runs"][0]["run_id"] = "f" * 64
    progress = Progress(plan("new"), 1)
    with pytest.raises(CantOpenError, match="changed after the app"):
        progress.tell(json.dumps(first))
    with pytest.raises(CantOpenError, match="changed after the app"):
        progress.tell(events("stopped")[1])
    assert progress.summary() == "No simulation to show"
    assert progress.end()
