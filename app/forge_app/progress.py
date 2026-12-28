# SPDX-License-Identifier: MIT
"""What a study will launch, what's done of it, and how long the rest should take.

forge says all of it: `forge plan --json` before it starts, and then the events of
`forge run --json` (docs/interfaces/commands.md). Here it's only counted, and the
times that forge expects are added up (APP-14).
"""

from __future__ import annotations

import heapq
import json
import math
import time
from dataclasses import dataclass
from statistics import fmean
from typing import TYPE_CHECKING, Any

from forge_app.errors import CantOpenError

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

PLAN_FORMAT = "plan/1"
EVENTS_FORMAT = "run-events/1"
"""The versions of forge's answers that this app reads. It refuses others."""

WORDS = {
    "coming": "waiting",
    "running": "running",
    "complete": "done",
    "done": "done",
    "failed": "failed",
    "interrupted": "stopped",
    "waiting": "not run, since its packing failed",
    "held": "run by another forge",
    "never": "not started",
    "lost": "not known",
}
"""Each state in words (APP-11). `coming`, `running`, `never` and `lost` are the
app's, the others forge's."""

LEFT = {"coming", "running"}
"""The states of what hasn't ended."""

MINUTE, HOUR = 60, 3600


@dataclass(frozen=True)
class Time:
    """How long something should take."""

    seconds: float
    guess: bool
    """Whether nothing like it has finished here, so it's from the study's file."""

    def __str__(self) -> str:
        """Say it as roughly as it's known."""
        if self.seconds < MINUTE:
            return "less than a minute"
        minutes = math.ceil(self.seconds / MINUTE)
        if self.seconds <= HOUR:
            return f"about {minutes} min"
        hours, minutes = divmod(10 * math.ceil(minutes / 10), 60)
        return f"about {hours} h" + (f" {minutes} min" if minutes else "")


@dataclass
class Item:
    """A packing or a specimen's simulation that forge launches."""

    id: str
    name: str
    expected: float | None
    """How long it should take, in s, if forge knows."""
    state: str = "coming"
    began: float = 0.0
    took: float | None = None
    why: str = ""
    """Why it failed, if it did."""

    @property
    def good(self) -> bool:
        """Whether there's a result, whoever made it."""
        return self.state in {"complete", "done"}


class Plan:
    """What `forge plan --json` answered."""

    def __init__(self, answer: str) -> None:
        """Read it."""
        found = _read(answer, PLAN_FORMAT)
        self.packings: list[dict[str, Any]] = found["packings"]
        self.runs: list[dict[str, Any]] = found["runs"]
        self.each = found["core_time"] / len(self.runs)
        """How long the study's file expects a simulation to take, in s."""
        self._several = len({run["variation"] for run in self.runs}) > 1

    def count(self, state: str) -> int:
        """Return how many simulations are in a state."""
        return sum(1 for run in self.runs if run["state"] == state)

    def chosen(self, *, failed: bool, stale: bool) -> tuple[list[Item], list[Item]]:
        """Return the packings and simulations that `forge run` would launch."""
        wanted = {"new"} | ({"failed"} if failed else set())
        wanted |= {"stale"} if stale else set()
        runs = [run for run in self.runs if run["state"] in wanted]
        needed = {run["packing_id"] for run in runs}
        return [
            self.item(packing["packing_id"])
            for packing in self.packings
            if packing["packing_id"] in needed and packing["state"] != "done"
        ], [self.item(run["run_id"]) for run in runs]

    def item(self, wanted: str) -> Item:
        """Return a packing or a simulation, by its ID."""
        for number, packing in enumerate(self.packings, 1):
            if packing["packing_id"] == wanted:
                return Item(wanted, f"Packing {number}", packing.get("expected_time"))
        run = next((run for run in self.runs if run["run_id"] == wanted), None)
        if run is None:
            raise _changed()
        name = f"Specimen {run['replicate']}"
        if self._several:
            name = f"{run['variation']}, specimen {run['replicate']}"
        return Item(wanted, name, run.get("expected_time"))


def needed(
    plan: Plan, packings: list[Item], runs: list[Item], jobs: int, now: float = 0.0
) -> Time:
    """Return how long what's left should take, `jobs` at a time.

    A time that forge doesn't expect is that of the ones that have finished
    since the start, or else a guess from the study's file.
    """
    total, guess = 0.0, False
    for kind, otherwise in ((packings, 0.0), (runs, plan.each)):
        took = [item.took for item in kind if item.took is not None]
        usual = fmean(took) if took else otherwise
        left = [item for item in kind if item.state in LEFT]
        guess |= not took and any(item.expected is None for item in left)
        times = {
            item.id: usual if item.expected is None else item.expected for item in left
        }
        total += _spread(
            (times[item.id] for item in left if item.state == "coming"),
            [
                max(0.0, times[item.id] - (now - item.began))
                for item in left
                if item.state == "running"
            ],
            jobs,
        )
    return Time(total, guess)


def _spread(coming: Iterable[float], running: list[float], jobs: int) -> float:
    """Return when the last one ends, if each starts as soon as there's room."""
    lanes = running + [0.0] * (jobs - len(running))
    heapq.heapify(lanes)
    for seconds in coming:
        heapq.heapreplace(lanes, lanes[0] + seconds)
    return max(lanes)


class Progress:
    """What's done of a study that was started, from its events."""

    def __init__(
        self, plan: Plan, jobs: int, clock: Callable[[], float] = time.monotonic
    ) -> None:
        """Start before the first event."""
        self._plan = plan
        self._jobs = jobs
        self._clock = clock
        self.planned = False
        """Whether forge has begun. From then on it can be stopped."""
        self.packings: list[Item] = []
        self.runs: list[Item] = []

    def tell(self, line: str) -> None:
        """Take in an event."""
        event = _read(line, EVENTS_FORMAT)
        if event["event"] == "planned":
            self.planned = True
            self.packings = [self._plan.item(one) for one in event["packings"]]
            self.runs = [self._plan.item(one["run_id"]) for one in event["runs"]]
            return
        item = self.item(event["id"])
        if event["event"] == "started":
            item.state, item.began = "running", self._clock()
        elif event["event"] == "ended":
            if event["state"] == "complete":
                item.took = self._clock() - item.began
            item.state = event["state"]
            item.why = event.get("failure", {}).get("message", "")

    def end(self) -> bool:
        """Take in that forge has ended. Return whether it had told every end.

        What it was still at is lost sight of: it may go on in its container.
        """
        left = [one for one in (*self.packings, *self.runs) if one.state in LEFT]
        for item in left:
            item.state = "never" if item.state == "coming" else "lost"
        return self.planned and not left

    def item(self, wanted: str) -> Item:
        """Return a packing or a simulation, by its ID."""
        for one in (*self.packings, *self.runs):
            if one.id == wanted:
                return one
        raise _changed()

    def left(self) -> Time:
        """Return how long the rest should take."""
        return needed(self._plan, self.packings, self.runs, self._jobs, self._clock())

    def summary(self) -> str:
        """Say what's done, what's going on and what's left: never a percentage."""
        if not self.planned:
            return "Starting forge…"
        said = self.counts()
        if any(item.state in LEFT for item in self.packings):
            packed = sum(1 for item in self.packings if item.good)
            said = f"Packing the spheres: {packed} of {len(self.packings)} done"
        elif not any(item.state in LEFT for item in self.runs):
            return said
        left = self.left()
        if not left.seconds:
            return f"{said}. This takes longer than expected"
        return f"{said}. {str(left).capitalize()} left" + (
            ", a rough guess" if left.guess else ""
        )

    def counts(self) -> str:
        """Say how many simulations are done, and what became of the others."""
        if not self.runs:
            return "No simulation to show"
        states = [item.state for item in self.runs]
        said = f"{sum(1 for i in self.runs if i.good)} of {len(states)} done"
        for state, words in WORDS.items():
            if state not in {"coming", "complete", "done"} and state in states:
                said += f", {states.count(state)} {words}"
        return said


def _changed() -> CantOpenError:
    """Return what to say when forge launches something that wasn't planned."""
    return CantOpenError(
        what="The study's files changed after the app had looked at them.",
        means="Its simulations go on, but the app can't show how far they are.",
        then="Let it finish, or stop it and start it again.",
    )


def _read(text: str, known: str) -> dict[str, Any]:
    """Read one of forge's answers, if it's in a format that we know."""
    reason: Exception | None = None
    version = None
    try:
        found: dict[str, Any] = json.loads(text)
        version = found["format"]
    except (ValueError, KeyError, TypeError) as error:
        reason = error
    if version != known:
        raise CantOpenError(
            what=f"This app can't read forge's answer: it says {version!r}, and the"
            f" app reads {known}.",
            means="No simulation is affected.",
            then="The app and forge come together: get them both from the same place.",
        ) from reason
    return found
