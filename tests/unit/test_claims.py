# SPDX-License-Identifier: MIT
"""Unit tests of claims and attempts (src/forge_yade/orchestration/claims.py).

They follow docs/interfaces/run-directory.md §3 and §5 on run directories
made up for the tests. Launchers racing are threads started together; the
atomicity they rely on is the file system's.
"""

from __future__ import annotations

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade.orchestration.claims import (
    ABANDONED_AFTER,
    ATTEMPTS,
    BROKEN,
    CHECKPOINT,
    CLAIM,
    HEARTBEAT_FILE,
    OWNER_FILE,
    Heartbeat,
    abandoned,
    claim,
    finish,
    release,
    set_aside,
    take_over,
)
from forge_yade.schemas.run_directory import Claim, read

if TYPE_CHECKING:
    from collections.abc import Callable

LAUNCHERS = 8
"""How many launchers race in the tests of races."""

OLD = 120.0
"""Seconds since the last heartbeat of a claim the heartbeat test starts with."""


@pytest.fixture
def run(tmp_path: Path) -> Path:
    """Return the path of a run directory that doesn't exist yet."""
    return tmp_path / "runs" / ("1" * 64)


def race[T](task: Callable[[], T]) -> list[T]:
    """Run `task` in several threads released at once, and return their results."""
    start = threading.Barrier(LAUNCHERS)

    def launcher() -> T:
        start.wait()
        return task()

    with ThreadPoolExecutor(LAUNCHERS) as pool:
        futures = [pool.submit(launcher) for _ in range(LAUNCHERS)]
        return [future.result() for future in futures]


def age(run: Path, seconds: float) -> int:
    """Make the claim `seconds` old; return its time in nanoseconds.

    That's its heartbeat's time or, without one, its folder's.
    """
    heartbeat = run / CLAIM / HEARTBEAT_FILE
    dated = heartbeat if heartbeat.exists() else run / CLAIM
    then = time.time_ns() - int(seconds * 1e9)
    os.utime(dated, ns=(then, then))
    return dated.stat().st_mtime_ns


# Tests of claiming, for run-directory.md §3.


@pytest.mark.req("EXP-10")
def test_a_claim_says_who_holds_the_directory(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The directory is made, with the owner and a first heartbeat in its claim."""
    job, task = 4242, 7
    monkeypatch.setenv("SLURM_ARRAY_JOB_ID", str(job))
    monkeypatch.setenv("SLURM_ARRAY_TASK_ID", str(task))
    assert claim(run)
    owner = read(run / CLAIM / OWNER_FILE, Claim)
    found = (owner.pid, owner.slurm_job, owner.slurm_array_task)
    assert found == (os.getpid(), job, task)
    assert (run / CLAIM / HEARTBEAT_FILE).is_file()
    assert not claim(run)


@pytest.mark.req("EXP-10")
def test_of_launchers_racing_for_a_claim_exactly_one_wins(run: Path) -> None:
    """Making a folder succeeds for one caller only (run-directory.md §6)."""
    assert sorted(race(lambda: claim(run))) == [False] * (LAUNCHERS - 1) + [True]


@pytest.mark.req("EXP-10")
def test_released_a_directory_keeps_everything_but_its_claim(run: Path) -> None:
    """A failed run keeps its files (EXP-11), and can be claimed again."""
    claim(run)
    (run / "log.txt").write_text("kept\n")
    release(run)
    assert [path.name for path in run.iterdir()] == ["log.txt"]
    assert claim(run)


# Tests of abandoned claims and taking them over, for run-directory.md §3.


@pytest.mark.req("EXP-10")
def test_a_claim_is_abandoned_after_15_minutes_without_a_heartbeat(run: Path) -> None:
    """Measured by the store's clock; a claim's first heartbeat counts too."""
    assert abandoned(run) is None
    claim(run)
    assert abandoned(run) is None
    age(run, ABANDONED_AFTER - 60)
    assert abandoned(run) is None
    last = age(run, ABANDONED_AFTER + 60)
    assert abandoned(run) == last
    assert not [path for path in run.parent.iterdir() if path != run]


@pytest.mark.req("EXP-10")
def test_a_claim_without_a_heartbeat_counts_from_when_it_was_made(run: Path) -> None:
    """A launcher that stopped right after mkdir leaves an empty claim."""
    (run / CLAIM).mkdir(parents=True)
    assert abandoned(run) is None
    then = time.time_ns() - int((ABANDONED_AFTER + 60) * 1e9)
    os.utime(run / CLAIM, ns=(then, then))
    assert abandoned(run) == then


@pytest.mark.req("EXP-10")
def test_an_abandoned_claim_is_taken_over_by_exactly_one_launcher(run: Path) -> None:
    """Every launcher saw it abandoned; one renames it, then claims the directory."""
    claim(run)
    last = age(run, ABANDONED_AFTER + 60)
    assert sorted(race(lambda: take_over(run, last))) == [False] * (LAUNCHERS - 1) + [
        True
    ]
    broken = run / f"{BROKEN}{last}"
    assert {path.name for path in broken.iterdir()} >= {OWNER_FILE, HEARTBEAT_FILE}
    assert abandoned(run) is None


@pytest.mark.req("EXP-10")
@pytest.mark.parametrize("empty", [False, True], ids=["with heartbeat", "empty"])
def test_a_late_launcher_cant_take_over_the_new_claim(
    run: Path, *, empty: bool
) -> None:
    """It saw the old claim abandoned; by the time it renames, there's a new one."""
    (run / CLAIM).mkdir(parents=True)
    if not empty:
        (run / CLAIM / HEARTBEAT_FILE).touch()
    then = time.time_ns() - int((ABANDONED_AFTER + 60) * 1e9)
    os.utime(run / CLAIM / ("" if empty else HEARTBEAT_FILE), ns=(then, then))
    last = abandoned(run)
    assert last is not None
    assert take_over(run, last)
    owner = (run / CLAIM / OWNER_FILE).read_bytes()
    assert not take_over(run, last)
    assert (run / CLAIM / OWNER_FILE).read_bytes() == owner


@pytest.mark.req("EXP-10")
def test_a_late_launcher_cant_take_over_a_claim_made_during_a_take_over(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even an empty claim's folder is never empty once renamed (decision 0027).

    Three launchers: the first renames the old claim, and at that very moment
    the second claims the run and the third, late, tries to take it over.
    """
    (run / CLAIM).mkdir(parents=True)
    last = age(run, ABANDONED_AFTER + 60)
    real = Path.rename
    others = []

    def rename(self: Path, target: Path) -> Path:
        moved = real(self, target)
        monkeypatch.undo()
        others.extend([claim(run), take_over(run, last)])
        return moved

    monkeypatch.setattr(Path, "rename", rename)
    first = take_over(run, last)
    assert [first, *others] == [False, True, False]
    assert (run / CLAIM / OWNER_FILE).is_file()


@pytest.mark.req("EXP-10")
def test_a_take_over_that_stopped_halfway_can_be_taken_over(
    run: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The claim counts as abandoned again, 15 minutes later."""
    (run / CLAIM).mkdir(parents=True)
    last = age(run, ABANDONED_AFTER + 60)

    def stopped(*_: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patched:
        patched.setattr(Path, "rename", stopped)
        with pytest.raises(KeyboardInterrupt):
            take_over(run, last)
    again = age(run, ABANDONED_AFTER + 60)
    assert abandoned(run) == again
    assert take_over(run, again)


# Tests of attempts and completion, for run-directory.md §4 and §5.


@pytest.mark.req("EXP-11", "DATA-4")
def test_earlier_attempts_are_set_aside_and_numbered(run: Path) -> None:
    """Everything but the claims and attempts/ moves; nothing is deleted."""
    claim(run)
    assert set_aside(run) == 0
    (run / "inputs.json").write_text("first\n")
    (run / "failure.json").write_text("first\n")
    (run / f"{BROKEN}1").mkdir()
    first_count = set_aside(run)
    (run / "inputs.json").write_text("second\n")
    assert (first_count, set_aside(run)) == (1, first_count + 1)
    assert {path.name for path in run.iterdir()} == {CLAIM, ATTEMPTS, f"{BROKEN}1"}
    first, second = run / ATTEMPTS / "1", run / ATTEMPTS / "2"
    assert {path.name for path in first.iterdir()} == {"inputs.json", "failure.json"}
    assert (second / "inputs.json").read_text() == "second\n"


@pytest.mark.req("DATA-4")
def test_a_complete_directory_keeps_only_what_it_needs(run: Path) -> None:
    """Checkpoints, broken claims and the claim go; outputs and attempts stay."""
    claim(run)
    for folder in (CHECKPOINT, f"{BROKEN}1", f"{ATTEMPTS}/1"):
        (run / folder).mkdir(parents=True)
        (run / folder / "file").touch()
    (run / "series.csv").touch()
    finish(run)
    assert {path.name for path in run.iterdir()} == {"series.csv", ATTEMPTS}


# Tests of the heartbeat, for run-directory.md §3.


@pytest.mark.req("EXP-10")
def test_the_heartbeat_touches_every_claim_held_and_no_other(tmp_path: Path) -> None:
    """Dropped claims stop beating; a released one doesn't stop the others."""
    held, dropped, gone = (tmp_path / name for name in ("held", "dropped", "gone"))
    for run in (held, dropped, gone):
        claim(run)
        age(run, OLD)
    with Heartbeat(every=0.01) as heartbeat:
        for run in (held, dropped, gone):
            heartbeat.hold(run)
        heartbeat.drop(dropped)
        release(gone)
        time.sleep(0.2)
    assert abandoned(held) is None
    assert time.time() - (dropped / CLAIM / HEARTBEAT_FILE).stat().st_mtime > OLD / 2
