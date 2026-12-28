# SPDX-License-Identifier: MIT
"""One simulation, read from the files that forge wrote about it.

The run-directory contract says what they are, and the test-plugin contract what
`test.toml` holds (docs/interfaces/). Nothing here writes, or computes a result
(APP-1): values are only turned into the unit that the test shows them in.
"""

from __future__ import annotations

import csv
import json
import re
import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import numpy as np

from forge_app.errors import CantOpenError
from forge_app.units import worth

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    import numpy.typing as npt

    Floats = npt.NDArray[np.float64]

RUN_FORMAT = "run-directory/1"
TEST_FORMAT = "test-plugin/1"
"""The versions of forge's files that this app reads. It refuses others."""

NAME = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
"""How forge names a kind of test, so a run can't name a file elsewhere."""

UNHARMED = "Nothing was changed. The simulation's files are as they were."


@dataclass(frozen=True)
class Measured:
    """Something the test measured, in the unit that it's shown in."""

    label: str
    unit: str
    values: Floats
    """One for each row of the curve."""


@dataclass(frozen=True)
class Frame:
    """A snapshot of the specimen."""

    step: int
    path: Path


@dataclass(frozen=True)
class Run:
    """A simulation that has ended."""

    folder: Path
    test: str
    """The test's name, for people."""
    material: str
    mark: str
    """What's known of the material, in words (APP-3)."""
    specimen: str
    ending: str
    """How it ended, in words (APP-11)."""
    steps: npt.NDArray[np.int64]
    """The step of each row of the curve."""
    x: Measured
    y: Measured
    """The axes of the test's curve."""
    others: tuple[Measured, ...]
    """What else the test measured."""
    frames: tuple[Frame, ...]
    """Its snapshots, first to last."""

    def row(self, step: int) -> int:
        """Return the last row of the curve recorded by a step."""
        return max(0, int(np.searchsorted(self.steps, step, side="right")) - 1)

    def nearest_frame(self, row: int) -> int:
        """Return which snapshot was taken nearest to a row of the curve."""
        taken = np.array([frame.step for frame in self.frames])
        return int(np.abs(taken - self.steps[row]).argmin())


def open_run(folder: Path, tests: Path) -> Run:
    """Read a run's folder. `tests` holds a folder for each kind of test."""
    if not (folder / "inputs.json").is_file():
        raise CantOpenError(
            what=f"{folder.name} isn't a simulation's folder: it has no inputs.json.",
            means=UNHARMED,
            then="Choose a folder inside the data store's runs folder.",
        )
    log = folder / "log.txt"
    try:
        return _read(folder, tests)
    except (OSError, ValueError, KeyError, TypeError, IndexError) as error:
        found = f"{type(error).__name__}: {error}"
        raise CantOpenError(
            what=f"This simulation's files can't be read. {found}",
            means=UNHARMED,
            then="If they were copied from elsewhere, copy them again. If forge has"
            " just made them, this app may be older than that forge.",
            log=log if log.is_file() else None,
        ) from error


def _read(folder: Path, tests: Path) -> Run:
    """Read what `open_run` returns; whatever is wrong raises."""
    inputs = _json(folder / "inputs.json")
    kind = inputs["identity"]["protocol"]["loading"]
    if not NAME.fullmatch(kind):
        message = f"{kind!r} isn't the name of a kind of test"
        raise ValueError(message)
    ending = _ending(folder)
    test = tomllib.loads((tests / kind / "test.toml").read_text(encoding="utf-8"))
    _check_format(test, TEST_FORMAT, "test.toml")
    steps, columns = _series(folder / "series.csv", list(test["measures"]))
    axes = {test["curve"][axis]["measure"] for axis in ("x", "y")}
    return Run(
        folder=folder,
        test=test["name"],
        material=inputs["description"]["material"],
        mark=_mark(inputs["description"]["origin"]),
        specimen=inputs["description"]["specimen"],
        ending=ending,
        steps=steps,
        x=_axis(test, "x", columns),
        y=_axis(test, "y", columns),
        others=tuple(
            _measured(measure, columns[name])
            for name, measure in test["measures"].items()
            if name not in axes
        ),
        frames=_frames(folder),
    )


def _mark(origin: Mapping[str, Any]) -> str:
    """Return a material's mark (the interface's spec, §2.3), from its origin."""
    if origin["kind"] == "literature":
        return "Given, from the literature. Nothing was checked here"
    message = (
        f"the material's origin is {origin['kind']!r}, which this app doesn't know"
    )
    raise ValueError(message)


def _ending(folder: Path) -> str:
    """Say how the run ended; one that hasn't can't be opened yet."""
    if (folder / "provenance.json").is_file():
        steps = _json(folder / "provenance.json")["timing"]["steps"]
        return f"Finished after {steps:,} steps"
    if (folder / "failure.json").is_file():
        why: str = _json(folder / "failure.json")["message"]
        return f"Failed: {why.removesuffix('.')}"
    raise CantOpenError(
        what="This simulation hasn't ended.",
        means="It goes on, if it's running: looking at it changes nothing.",
        then="Open it once it has ended.",
    )


def _frames(folder: Path) -> tuple[Frame, ...]:
    """List the snapshots, in the order they were taken."""
    paths = sorted((folder / "snapshots").glob("*.vtp"))
    if not paths:
        raise CantOpenError(
            what="This simulation has no snapshots of its specimen.",
            means="Its curve and its results are fine. forge began to save snapshots"
            " on 2026-12-26, and this simulation may be from before.",
            then="Run its study again to get them, or open a newer simulation.",
        )
    return tuple(Frame(int(path.stem), path) for path in paths)


def _json(path: Path) -> dict[str, Any]:
    """Read one of the run's JSON files, if it's in a format that we know."""
    found: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    _check_format(found, RUN_FORMAT, path.name)
    return found


def _check_format(found: Mapping[str, Any], known: str, name: str) -> None:
    """Refuse a file of a version that this app doesn't know."""
    if found.get("format") != known:
        message = f"{name} says {found.get('format')!r}, and this app reads {known}"
        raise ValueError(message)


def _series(
    path: Path, measures: list[str]
) -> tuple[npt.NDArray[np.int64], dict[str, Floats]]:
    """Read the curve: the step of each row, and each measure's values."""
    with path.open(encoding="utf-8", newline="") as file:
        rows = list(csv.DictReader(file))
    if not rows:
        message = f"{path.name} has no rows"
        raise ValueError(message)
    steps = np.array([int(row["step"]) for row in rows], dtype=np.int64)
    return steps, {
        name: np.array([float(row[name]) for row in rows]) for name in measures
    }


def _measured(measure: Mapping[str, Any], values: Floats) -> Measured:
    """Turn a measure's values into the unit that it's shown in."""
    shown = measure.get("shown_in", measure["unit"])
    return Measured(measure["label"], shown, values / worth(measure["unit"], shown))


def _axis(
    test: Mapping[str, Any], axis: str, columns: Mapping[str, Floats]
) -> Measured:
    """Return an axis of the test's curve: a measure, relabelled or flipped."""
    drawn = test["curve"][axis]
    found = _measured(test["measures"][drawn["measure"]], columns[drawn["measure"]])
    # Adding 0 turns a flipped zero, -0.0, into 0.0.
    values = 0.0 - found.values if drawn.get("flipped", False) else found.values
    return Measured(drawn.get("label", found.label), found.unit, values)
