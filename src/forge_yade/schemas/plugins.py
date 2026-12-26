# SPDX-License-Identifier: MIT
"""A test plugin's `test.toml`: what a kind of test is (APP-9).

The contract is `docs/interfaces/test-plugin.md` (decision 0031). A plugin is
a folder with three files, and this one describes the test without running
the other two (APP-36): its settings, what it measures while the specimen is
loaded, how its curve is drawn, and the results computed from it.

Users write plugins, keep them outside this repo and send them to each other,
so the file names its format version, unlike the configs in git (ARCH-11).
"""

from __future__ import annotations

import math
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Annotated, Any, Literal, Self

from pydantic import Discriminator, Field, Tag, model_validator

from forge_yade.schemas import results, run_directory
from forge_yade.schemas.base import Column, Model, Text
from forge_yade.schemas.catalog import MAX_STEPS, SettingValue

if TYPE_CHECKING:
    from pathlib import Path

Format = Literal["test-plugin/1"]

FORMAT: Format = "test-plugin/1"
"""The format version this forge writes."""

TEST_FILE = "test.toml"
"""What the test is: this module's `Plugin`."""

LOADING_FILE = "loading.py"
"""How YADE carries it out: `load(omega, settings, run)`."""

RESULTS_FILE = "results.py"
"""How its curve becomes numbers, and which settings clash."""

UNITS: dict[str, dict[str, float]] = {
    "1": {"%": 0.01},
    "m": {"mm": 1e-3},
    "s": {"ms": 1e-3},
    "1/s": {},
    "N": {"kN": 1e3},
    "Pa": {"kPa": 1e3, "MPa": 1e6, "GPa": 1e9},
    "rad": {"deg": math.pi / 180},
}
"""The SI units that a plugin's values can have, `1` for none (EXP-2). Each has
the other units its values can be shown in, with what one of them is worth."""

LOADING = "loading"
"""The key that names the kind of test beside its settings, so no setting can be
called that: `loading = "uniaxial-compression"` in a study or a run's inputs."""

SERIES_COLUMNS = tuple(column.name for column in run_directory.SERIES_COLUMNS)
"""The columns that forge writes in every `series.csv`, before the measures."""

RUN_COLUMNS = tuple(column.name for column in results.RUN_COLUMNS)
"""The columns that forge writes in every `metrics.csv`, before the results."""

Name = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
"""The name of a setting, group, measure or result, in files and in paths."""

Problem = tuple[tuple[str, ...], str]
"""What's wrong with a setting: where it is, name by name, then what."""


class SettingsError(Exception):
    """Settings that a test can't have, with each problem found."""

    def __init__(self, problems: Sequence[Problem]) -> None:
        """Keep the problems, so that messages can say where each value is set."""
        super().__init__("; ".join(f"{'.'.join(at)}: {what}" for at, what in problems))
        self.problems = list(problems)


class ScriptError(ValueError):
    """A plugin's script that did something else than its contract says."""


class Quantity(Model):
    """A number with a unit: a measure, or a result."""

    label: Text
    """Its short name, as forms, figures and tables show it."""

    meaning: Text
    """What it is, in a sentence or two."""

    unit: Text
    """Its SI unit, or 1 when it has none (EXP-2): one of `UNITS`."""

    shown_in: Text | None = None
    """The unit it's shown in: `unit` if not given, or another of `UNITS`."""

    @model_validator(mode="after")
    def _known_units(self) -> Self:
        if self.unit not in UNITS:
            message = f"unit {self.unit!r} isn't one of {', '.join(UNITS)}"
            raise ValueError(message)
        shown = (self.unit, *UNITS[self.unit])
        if self.shown_in is not None and self.shown_in not in shown:
            message = f"shown_in {self.shown_in!r} isn't one of {', '.join(shown)}"
            raise ValueError(message)
        return self

    @property
    def shown(self) -> str:
        """The unit it's shown in."""
        return self.shown_in or self.unit

    @property
    def size(self) -> float:
        """What one of the unit it's shown in is worth, in its SI unit."""
        return UNITS[self.unit].get(self.shown, 1.0)


class Setting(Quantity):
    """A setting: a number that the user can change, within its limits."""

    whole: bool = False
    """Whether it takes whole numbers only, such as a number of steps."""

    default: SettingValue
    """The value it has until the user sets another. It's always shown, and
    recorded with each run like any other value (ARCH-3)."""

    min: SettingValue | None = None
    """The smallest value it takes."""

    above: SettingValue | None = None
    """It takes only values greater than this. Given instead of `min`."""

    max: SettingValue | None = None
    """The largest value it takes."""

    below: SettingValue | None = None
    """It takes only values less than this. Given instead of `max`."""

    def accept(self, value: object) -> int | float:
        """Return a value as the setting takes it, or refuse it (`ValueError`).

        A setting that isn't `whole` gives a float even for `1`, so that `1`
        and `1.0` give a run the same ID (DATA-6).
        """
        if isinstance(value, bool) or not isinstance(value, int | float):
            message = f"{value!r} isn't a number"
            raise ValueError(message)  # noqa: TRY004 - pydantic reports only these
        if self.whole and not isinstance(value, int):
            message = f"{value!r} isn't a whole number, written without a point"
            raise ValueError(message)
        if not math.isfinite(value):
            message = f"{value!r} isn't a finite number"
            raise ValueError(message)
        for broken, words, limit in (
            (self.min is not None and value < self.min, "at least", self.min),
            (self.above is not None and value <= self.above, "above", self.above),
            (self.max is not None and value > self.max, "at most", self.max),
            (self.below is not None and value >= self.below, "below", self.below),
        ):
            if broken:
                message = f"{value!r} isn't {words} {limit!r}"
                raise ValueError(message)
        return value if self.whole else float(value)

    @model_validator(mode="after")
    def _one_limit_each_way(self) -> Self:
        if self.min is not None and self.above is not None:
            message = "min and above: give one of them"
            raise ValueError(message)
        if self.max is not None and self.below is not None:
            message = "max and below: give one of them"
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _default_within_the_limits(self) -> Self:
        try:
            self.accept(self.default)
        except ValueError as error:
            message = f"default: {error}"
            raise ValueError(message) from error
        return self


class Group(Model):
    """Settings that belong together, such as the platens'."""

    label: Text
    """Its short name, as forms show it."""

    meaning: Text
    """What its settings describe."""

    settings: Annotated[dict[Name, Setting], Field(min_length=1)]
    """Its settings, in the order they're shown. A group holds no group."""


def _kind(value: Any) -> str:  # noqa: ANN401 - whatever the file holds
    """Say which of the two a table of `[settings]` is: a group has `settings`."""
    if isinstance(value, Group):
        return "group"
    return "group" if isinstance(value, dict) and "settings" in value else "setting"


class Axis(Model):
    """An axis of the test's curve."""

    measure: Name
    """The measure it shows, in the unit that the measure is shown in."""

    label: Text | None = None
    """What it's called: the measure's label, if not given."""

    flipped: bool = False
    """Whether values are drawn with their sign changed, such as a compression
    that's recorded as negative and drawn as positive."""


class Curve(Model):
    """The curve that stands for the test, live and in figures."""

    x: Axis
    """The horizontal axis."""

    y: Axis
    """The vertical axis."""


class Plugin(Model):
    """A plugin's `test.toml`."""

    format: Format
    """The format version: `test-plugin/1`."""

    name: Text
    """The test's name, as people read it. In files, the name of the plugin's
    folder stands for it."""

    meaning: Text
    """What's done to the specimen, and when the test stops."""

    specimen: Literal["box"]
    """The shape of the specimens it takes: `box`, for now."""

    settings: dict[
        Name,
        Annotated[
            Annotated[Setting, Tag("setting")] | Annotated[Group, Tag("group")],
            Discriminator(_kind),
        ],
    ]
    """Its settings and groups of settings, in the order they're shown."""

    measures: Annotated[dict[Name, Quantity], Field(min_length=1)]
    """What it records while the specimen is loaded: the columns of `series.csv`,
    in order, after `SERIES_COLUMNS`."""

    curve: Curve
    """How its curve is drawn."""

    results: Annotated[dict[Name, Quantity], Field(min_length=1)]
    """The numbers computed from the curve: the columns of `metrics.csv`, in
    order, after `RUN_COLUMNS`."""

    @model_validator(mode="after")
    def _names_left_to_forge(self) -> Self:
        for part, names, taken in (
            ("settings", self.settings, (LOADING,)),
            ("measures", self.measures, SERIES_COLUMNS),
            ("results", self.results, RUN_COLUMNS),
        ):
            for name in taken:
                if name in names:
                    message = f"{part}.{name}: forge uses this name itself"
                    raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _has_a_step_limit(self) -> Self:
        limit = self.settings.get(MAX_STEPS)
        if not isinstance(limit, Setting):
            message = f"settings.{MAX_STEPS}: missing; every test has a step limit"
            raise ValueError(message)  # noqa: TRY004 - pydantic reports only these
        lowest = limit.min if limit.above is None else limit.above + 1
        if not limit.whole or limit.unit != "1" or lowest is None or lowest < 1:
            message = (
                f"settings.{MAX_STEPS}: a step limit is whole, has the unit 1,"
                " and is above 0"
            )
            raise ValueError(message)
        return self

    @model_validator(mode="after")
    def _curve_of_its_measures(self) -> Self:
        for name, axis in (("x", self.curve.x), ("y", self.curve.y)):
            if axis.measure not in self.measures:
                message = f"curve.{name}: {axis.measure!r} isn't one of the measures"
                raise ValueError(message)
        return self

    def series_columns(self) -> tuple[Column, ...]:
        """Return the columns of the test's `series.csv`."""
        return (*run_directory.SERIES_COLUMNS, *_columns(self.measures))

    def result_columns(self) -> tuple[Column, ...]:
        """Return a column for each of the test's results."""
        return _columns(self.results)

    def complete(self, given: Mapping[str, object]) -> dict[str, Any]:
        """Return every setting's value: the one given, or else its default.

        Raises `SettingsError` with every problem: a name that isn't a
        setting's, or a value that one doesn't take.
        """
        problems: list[Problem] = []
        found = _complete(self.settings, given, (), problems)
        if problems:
            raise SettingsError(problems)
        return found


def _columns(quantities: Mapping[str, Quantity]) -> tuple[Column, ...]:
    return tuple(
        Column(name=name, unit=quantity.unit, meaning=quantity.meaning)
        for name, quantity in quantities.items()
    )


def _complete(
    settings: Mapping[str, Setting | Group],
    given: Mapping[str, object],
    where: tuple[str, ...],
    problems: list[Problem],
) -> dict[str, Any]:
    """Return a table of settings' values, adding what's wrong to `problems`."""
    problems += [
        ((*where, name), "no such setting") for name in given if name not in settings
    ]
    found: dict[str, Any] = {}
    for name, setting in settings.items():
        here = (*where, name)
        if isinstance(setting, Group):
            table = given.get(name, {})
            if isinstance(table, Mapping):
                found[name] = _complete(setting.settings, table, here, problems)
            else:
                problems.append((here, f"{table!r} isn't a table of settings"))
            continue
        try:
            found[name] = setting.accept(given.get(name, setting.default))
        except ValueError as error:
            problems.append((here, str(error)))
    return found


@dataclass(frozen=True)
class KindOfTest:
    """A kind of test, read from its plugin's folder.

    `config/` reads it, and the components that need it are given it, so none
    of them has to know where plugins are, or what kinds there are (APP-8).

    Two are equal if they're of the same folder and say the same. The functions
    don't count, since each reading makes new ones: whether a script changed is
    the fingerprints' to say.
    """

    name: str
    """Its name in files: its folder's."""

    folder: Path
    """Its plugin's folder."""

    about: Plugin
    """Its `test.toml`."""

    results: Callable[
        [Mapping[str, Sequence[float]], Mapping[str, Any], Mapping[str, Any]],
        dict[str, float],
    ] = field(compare=False)
    """Runs its `results.py` on a curve, the settings and the specimen's shape, and
    returns each result, in `test.toml`'s order. Raises a `ValueError` that says
    why if the curve can't give one."""

    problems: Callable[[Mapping[str, Any]], list[str]] = field(compare=False)
    """Runs its `results.py` to find what's wrong between settings."""
