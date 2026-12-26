# SPDX-License-Identifier: MIT
"""A study's results against another set's, metric by metric (REPRO-6).

The study's key metrics are tested against their margins; its other metrics
are reported, not tested. The other set is a results folder from anywhere:
another machine's, or an archive's. Its runs must be other runs of the same
study: a run says nothing about whether it can be reproduced by itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

from forge_yade.analysis.agreement import (
    FEWEST,
    compare,
    replicates_needed,
    scatter,
    whole,
)
from forge_yade.analysis.results import ResultsError

if TYPE_CHECKING:
    from forge_yade.analysis.agreement import Agreement, Interval, Values
    from forge_yade.schemas.plugins import KindOfTest
    from forge_yade.schemas.study import StudySettings

DEFAULT_MARGIN = 0.02
"""A key metric's margin unless the study sets another (REPRO-6)."""

Verdict = Literal["agrees", "differs", "undecided"]
"""Whether a metric agrees within its margin. When it doesn't, either the
difference is too large, or the interval is too wide for lack of runs."""


@dataclass(frozen=True)
class Compared:
    """A metric of the study, compared between the two sets."""

    metric: str
    """The metric's name."""

    margin: float | None
    """Its margin, if it's a key metric; others aren't tested."""

    agreement: Agreement
    """How it compares."""

    @property
    def verdict(self) -> Verdict | None:
        """Whether a key metric agrees; None for the others."""
        if self.margin is None:
            return None
        return verdict(self.agreement.overall, self.margin)

    @property
    def needed(self) -> int | None:
        """About how many replicates each set needs, if the sets truly agree."""
        if self.margin is None:
            return None
        return replicates_needed(self.agreement.scatter, self.margin)


@dataclass(frozen=True)
class Shortage:
    """A key metric that the study has too few replicates for."""

    metric: str
    """The metric's name."""

    margin: float
    """Its margin."""

    scatter: float
    """Its relative scatter between the replicates run so far."""

    replicates: int
    """How many replicates the scatter comes from."""

    needed: int
    """About how many replicates each set needs."""


def verdict(interval: Interval, margin: float) -> Verdict:
    """Return whether an interval shows agreement, a difference, or neither."""
    if interval.within(margin):
        return "agrees"
    return "undecided" if abs(interval.difference) < margin else "differs"


def margins(settings: StudySettings, kind: KindOfTest) -> dict[str, float]:
    """Return each key metric's margin, in the study's order."""
    found = {
        key if isinstance(key, str) else key.name: (
            DEFAULT_MARGIN if isinstance(key, str) else key.margin
        )
        for key in settings.key_metrics
    }
    known = list(kind.about.results)
    if unknown := [name for name in found if name not in known]:
        message = (
            f"no metric {', '.join(map(repr, unknown))} to compare:"
            f" {kind.name} has {', '.join(known)}"
        )
        raise ResultsError(message)
    return found


def compare_metrics(
    new: dict[str, Values], original: dict[str, Values], margin: dict[str, float]
) -> list[Compared]:
    """Compare every metric: the key metrics first, then the others."""
    if set(new) != set(original):
        message = (
            f"the study's results are {', '.join(new)}, and the other set's"
            f" {', '.join(original)}: the test changed in between"
        )
        raise ResultsError(message)
    for values, whose in ((new, "the study"), (original, "the other set")):
        count = replicates(values)
        if count < FEWEST:
            message = (
                f"{whose} has {count} replicate(s) complete in every variation;"
                f" a comparison needs at least {FEWEST}"
            )
            raise ResultsError(message)
    names = [*margin, *(name for name in original if name not in margin)]
    return [
        Compared(name, margin.get(name), compare(new[name], original[name]))
        for name in names
    ]


def replicates(values: dict[str, Values]) -> int:
    """Return how many replicates are complete in every variation."""
    first = whole(next(iter(values.values())))
    return len(next(iter(first.values())))


def shortages(
    values: dict[str, Values], margin: dict[str, float], planned: int
) -> list[Shortage]:
    """Return the key metrics that need more replicates than the study plans.

    They're judged by the scatter of the runs so far; with fewer than
    `FEWEST` replicates there is none, so nothing is known yet.
    """
    found = []
    for name, allowed in margin.items():
        spread = scatter(values[name])
        if spread is None:
            continue
        needed = replicates_needed(spread, allowed)
        if needed > planned:
            found.append(Shortage(name, allowed, spread, replicates(values), needed))
    return found
