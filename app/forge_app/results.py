# SPDX-License-Identifier: MIT
"""A study's results: what `forge results --json` answers, with each curve.

docs/interfaces/commands.md, §4, says what the answer holds. Nothing here computes a
result (APP-1): values are only turned into the unit that the test shows them in.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from forge_app.commands import read_answer
from forge_app.errors import CantOpenError
from forge_app.runs import read_curve, read_test
from forge_app.units import worth

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from forge_app.runs import Curve

FORMAT = "study-results/1"
"""The version of forge's answer that this app reads. It refuses others."""

LEFT_OUT = {
    "failed": "failed",
    "stale": "made by an earlier version of forge",
    "new": "not done yet",
}
"""Each state of a specimen that has no results, in words (APP-11)."""


@dataclass(frozen=True)
class Quantity:
    """Something that the test finds out about a specimen."""

    name: str
    """What forge calls it."""
    label: str
    unit: str
    """The unit that it's shown in."""
    meaning: str
    worth: float
    """What one of that unit is worth in the unit of forge's answer."""


@dataclass(frozen=True)
class Specimen:
    """One specimen of a variation."""

    number: int
    id: str
    """Its simulation's ID, which names its folder."""
    state: str
    values: dict[str, float] | None
    """What the test found out, by name, in the units shown. None unless it's done."""
    curve: Curve | None


@dataclass(frozen=True)
class Variation:
    """One of the study's variations."""

    name: str
    """What forge calls it."""
    label: str
    """What sets it apart from the others, in forge's words."""
    specimens: tuple[Specimen, ...]
    mean: dict[str, float] | None
    """None if no specimen is done."""
    deviation: dict[str, float] | None
    """The standard deviation between specimens. None with fewer than two."""

    @property
    def done(self) -> int:
        """How many of its specimens are done."""
        return sum(1 for one in self.specimens if one.values is not None)


@dataclass(frozen=True)
class Results:
    """A study's results."""

    study: str
    test: str
    """The test's name, for people."""
    quantities: tuple[Quantity, ...]
    variations: tuple[Variation, ...]

    def count(self, state: str | None = None) -> int:
        """Return how many specimens there are, or how many in a state."""
        return sum(
            1
            for variation in self.variations
            for one in variation.specimens
            if state in {None, one.state}
        )

    def left_out(self) -> str:
        """Say which specimens have no results, or nothing if all have."""
        found = [(self.count(state), words) for state, words in LEFT_OUT.items()]
        return ", ".join(f"{count} {words}" for count, words in found if count)


def read_results(answer: str, runs: Path, tests: Path) -> Results:
    """Read forge's answer, and the curves of the specimens that are done.

    `runs` holds a folder for each simulation, and `tests` one for each kind of test.
    """
    found = read_answer(answer, FORMAT)
    try:
        return _read(found, runs, tests)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        raise CantOpenError(
            what=f"These results can't be read. {type(error).__name__}: {error}",
            means="Nothing was changed. The study's files are as they were.",
            then="Open the results again. If that doesn't help, this app may be older"
            " than the forge that it works with.",
        ) from error


def _read(found: Mapping[str, Any], runs: Path, tests: Path) -> Results:
    """Read what `read_results` returns; whatever is wrong raises."""
    test = read_test(tests, found["test"])
    quantities = {name: _quantity(name, one) for name, one in test["results"].items()}

    def shown(values: Mapping[str, float] | None) -> dict[str, float] | None:
        if values is None:
            return None
        return {name: value / quantities[name].worth for name, value in values.items()}

    return Results(
        study=found["study"],
        test=test["name"],
        quantities=tuple(quantities.values()),
        variations=tuple(
            Variation(
                name=variation["name"],
                label=variation["label"],
                specimens=tuple(
                    Specimen(
                        number=run["replicate"],
                        id=run["run_id"],
                        state=run["state"],
                        values=shown(run.get("values")),
                        curve=read_curve(runs / run["run_id"], test)
                        if "values" in run
                        else None,
                    )
                    for run in variation["runs"]
                ),
                mean=shown(variation.get("mean")),
                deviation=shown(variation.get("std")),
            )
            for variation in found["variations"]
        ),
    )


def _quantity(name: str, about: Mapping[str, Any]) -> Quantity:
    """Read what a result is, from the test's file."""
    unit = about.get("shown_in", about["unit"])
    return Quantity(
        name, about["label"], unit, about["meaning"], worth(about["unit"], unit)
    )
