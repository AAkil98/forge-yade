# SPDX-License-Identifier: MIT
"""Unit tests of a test plugin's `test.toml`, src/forge_yade/schemas/plugins.py.

The examples are in tests/examples/test-plugins/1/. Compression's holds what the
code says of compression today, and is compared with it: if the format can't
hold a real test, that shows here, before the code moves into a plugin.
"""

from __future__ import annotations

import copy
import math
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import annotated_types
import pytest
from pydantic import ValidationError

from forge_yade.exhibits.builders import AXES
from forge_yade.schemas import results
from forge_yade.schemas.catalog import Platens, UniaxialCompression
from forge_yade.schemas.plugins import (
    LOADING,
    RUN_COLUMNS,
    SERIES_COLUMNS,
    UNITS,
    Group,
    Plugin,
    Setting,
)
from forge_yade.schemas.run_directory import SERIES

if TYPE_CHECKING:
    from collections.abc import Mapping

    from forge_yade.schemas.base import Column, Model
    from forge_yade.schemas.plugins import Axis, Quantity

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "tests/examples/test-plugins/1"
KIND = "uniaxial-compression"
COMPRESSION = EXAMPLES / KIND / "test.toml"
BENDING = EXAMPLES / "three-point-bending/test.toml"

# Passed as a value to `changed`, removes the key.
DELETE = object()


def read(path: Path) -> dict[str, Any]:
    """Return a TOML file's contents."""
    return tomllib.loads(path.read_text(encoding="utf-8"))


def changed(dotted: str, value: object, path: Path = BENDING) -> dict[str, Any]:
    """Return an example's contents, with one value set by its dotted path."""
    data = read(path)
    *parents, last = dotted.split(".")
    table = data
    for key in parents:
        table = table[key]
    if value is DELETE:
        del table[last]
    else:
        table[last] = copy.deepcopy(value)
    return data


def refused(data: dict[str, Any]) -> str:
    """Return what's said of a file that isn't valid."""
    with pytest.raises(ValidationError) as raised:
        Plugin.model_validate(data)
    return str(raised.value)


@pytest.mark.req("APP-9", "ARCH-10")
@pytest.mark.parametrize("path", [COMPRESSION, BENDING], ids=lambda p: p.parent.name)
def test_both_example_tests_are_valid(path: Path) -> None:
    """Two kinds of test, since a format that has held only one is unproven."""
    Plugin.model_validate(read(path))


# Compression as the code has it today, against its test.toml.


def limits(schema: type[Model], name: str) -> dict[str, float]:
    """Return a field's limits in a schema, by the names that settings give them."""
    names = {
        annotated_types.Gt: ("above", "gt"),
        annotated_types.Ge: ("min", "ge"),
        annotated_types.Lt: ("below", "lt"),
        annotated_types.Le: ("max", "le"),
    }
    field = schema.model_fields[name]
    # An optional field's limits are on the type inside the `| None`.
    metadata = [*field.metadata]
    for part in getattr(field.annotation, "__args__", ()):
        for item in getattr(part, "__metadata__", ()):
            metadata += getattr(item, "metadata", [item])
    return {
        names[type(item)][0]: getattr(item, names[type(item)][1])
        for item in metadata
        if type(item) in names
    }


def unit_of(schema: type[Model], name: str) -> str:
    """Return the unit that a schema gives a field."""
    found = schema.model_json_schema()["properties"][name]
    units = [found, *found.get("anyOf", [])]
    return next(str(part["unit"]) for part in units if "unit" in part)


def check_settings(settings: Mapping[str, object], schema: type[Model]) -> None:
    """Check settings against the fields of today's schema: names, units, limits."""
    for name, setting in settings.items():
        if isinstance(setting, Group):
            continue
        assert isinstance(setting, Setting)
        given = {k: getattr(setting, k) for k in ("min", "above", "max", "below")}
        assert {k: v for k, v in given.items() if v is not None} == limits(schema, name)
        assert setting.unit == unit_of(schema, name), name


@pytest.mark.req("APP-9")
def test_the_format_holds_compressions_settings() -> None:
    """Each one that the code has, under its name, with its unit and its limits."""
    plugin = Plugin.model_validate(read(COMPRESSION))
    assert {LOADING, *plugin.settings} == set(UniaxialCompression.model_fields)
    check_settings(plugin.settings, UniaxialCompression)
    platens = plugin.settings["platens"]
    assert isinstance(platens, Group)
    assert set(platens.settings) == set(Platens.model_fields)
    check_settings(platens.settings, Platens)


def defaults(settings: Mapping[str, object]) -> dict[str, Any]:
    """Return the settings' defaults, laid out as a study or a run has them."""
    found: dict[str, Any] = {}
    for name, setting in settings.items():
        if isinstance(setting, Group):
            found[name] = defaults(setting.settings)
        elif isinstance(setting, Setting):
            found[name] = setting.accept(setting.default)
    return found


@pytest.mark.req("APP-9", "ARCH-11")
def test_settings_laid_out_by_name_are_what_a_run_records_today() -> None:
    """So the runs that are stored already can be read as a plugin's (0031)."""
    plugin = Plugin.model_validate(read(COMPRESSION))
    catalog = read(REPO / f"catalog/protocols/{KIND}.toml")
    today = UniaxialCompression.model_validate(catalog)
    assert {LOADING: KIND, **defaults(plugin.settings)} == today.model_dump()


def check_columns(quantities: Mapping[str, Quantity], columns: list[Column]) -> None:
    """Check measures or results against today's columns, in order."""
    given = [(name, q.unit, q.meaning) for name, q in quantities.items()]
    assert given == [(c.name, c.unit, c.meaning) for c in columns]


@pytest.mark.req("APP-9")
def test_the_format_holds_what_compression_measures() -> None:
    """The columns of its files, and the axes of its figure, stay as they are."""
    plugin = Plugin.model_validate(read(COMPRESSION))
    first, columns = SERIES[KIND][:2], SERIES[KIND][2:]
    assert tuple(column.name for column in first) == SERIES_COLUMNS
    check_columns(plugin.measures, list(columns))
    check_columns(plugin.results, list(results.METRICS[KIND]))

    def drawn(axis: Axis) -> str:
        measure = plugin.measures[axis.measure]
        assert axis.flipped
        return f"{axis.label} ({measure.shown_in})"

    assert (drawn(plugin.curve.x), drawn(plugin.curve.y)) == AXES[KIND]


@pytest.mark.req("APP-9")
def test_the_names_kept_from_results_are_those_that_forge_writes() -> None:
    """They're written out in plugins.py, so that runs don't depend on results.py."""
    assert tuple(column.name for column in results.RUN_COLUMNS) == RUN_COLUMNS


# What the format refuses.


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize(
    ("dotted", "value", "said"),
    [
        ("format", "test-plugin/2", "test-plugin/1"),
        ("format", DELETE, "Field required"),
        ("colour", "red", "Extra inputs"),
        ("specimen", "cylinder", "'box'"),
        ("settings.span.colour", "red", "Extra inputs"),
        ("settings.span.label", DELETE, "Field required"),
        ("settings.span.meaning", "", "at least 1 character"),
        ("settings.span.default", DELETE, "Field required"),
        ("settings.span.default", "0.15", "should be a valid"),
        ("settings.span.default", True, "should be a valid"),
        ("settings.span.default", math.nan, "finite number"),
        ("settings.span.default", 0.001, "default: 0.001 isn't at least 0.01"),
        ("settings.span.above", 0.0, "min and above: give one of them"),
        ("settings.max_steps.default", 5.0e6, "isn't a whole number"),
        ("settings.max_steps", DELETE, "every test has a step limit"),
        ("settings.max_steps.whole", False, "a step limit is whole"),
        ("settings.max_steps.min", DELETE, "and is above 0"),
        ("settings.max_steps.min", 0, "and is above 0"),
        ("settings.Span", {}, "should match pattern"),
        ("measures", {}, "at least 1 item"),
        ("results", {}, "at least 1 item"),
        ("measures.force.unit", "kN", "unit 'kN' isn't one of"),
        ("measures.force.shown_in", "MPa", "shown_in 'MPa' isn't one of N, kN"),
        ("curve.y.measure", "stress", "curve.y: 'stress' isn't one of the measures"),
        ("curve.y", DELETE, "Field required"),
    ],
)
def test_a_file_that_isnt_right_is_refused(
    dotted: str, value: object, said: str
) -> None:
    """Each with a message that says what's wrong."""
    assert said in refused(changed(dotted, value))


@pytest.mark.req("APP-9")
@pytest.mark.parametrize(
    ("part", "name"),
    [
        ("settings", LOADING),
        *(("measures", name) for name in SERIES_COLUMNS),
        *(("results", name) for name in RUN_COLUMNS),
    ],
)
def test_a_name_that_forge_uses_is_refused(part: str, name: str) -> None:
    """Otherwise a file would hold two columns, or two keys, of one name."""
    other = next(iter(read(BENDING)[part].values()))
    said = refused(changed(f"{part}.{name}", other))
    assert f"{part}.{name}: forge uses this name itself" in said


@pytest.mark.req("APP-9")
def test_a_group_holds_settings_and_no_group() -> None:
    """One level is what a form can show, and what a dotted path needs."""
    group = {"label": "a", "meaning": "b", "settings": read(BENDING)["settings"]}
    Plugin.model_validate(changed("settings.supports", group))
    deeper = {**group, "settings": {"inner": group}}
    assert "settings.supports.group" in refused(changed("settings.supports", deeper))
    empty = {**group, "settings": {}}
    assert "at least 1 item" in refused(changed("settings.supports", empty))


def setting(**given: object) -> Setting:
    """Return a made-up setting with these values."""
    words = {"label": "a", "meaning": "b", "unit": "1"}
    return Setting.model_validate({**words, "default": 1, **given})


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize(
    ("limits_", "taken", "not_taken"),
    [
        ({"min": 0, "max": 2}, [0, 1.5, 2], [-0.1, 2.1]),
        ({"above": 0, "below": 2}, [0.1, 1.9], [0, 2]),
        ({}, [-1e30, 1e30], ["1", True, None, math.inf, math.nan]),
        ({"whole": True, "above": 0}, [1, 10], [0, 1.0, 1.5]),
    ],
    ids=["from and to", "between", "any number", "whole"],
)
def test_a_setting_takes_the_values_within_its_limits(
    limits_: dict[str, object], taken: list[float], not_taken: list[object]
) -> None:
    """And says why it refuses another."""
    made = setting(**limits_)
    for value in taken:
        assert made.accept(value) == value
    for other in not_taken:
        with pytest.raises(ValueError, match="isn't"):
            made.accept(other)


@pytest.mark.req("DATA-6")
def test_a_whole_number_in_an_ordinary_setting_reads_as_a_float() -> None:
    """So `1` and `1.0` give a run the same ID."""
    assert type(setting().accept(1)) is float
    assert type(setting(whole=True).accept(1)) is int


@pytest.mark.req("EXP-2")
def test_every_unit_shown_is_worth_a_positive_number_of_the_si_unit() -> None:
    """And no name stands for two units."""
    shown = [name for others in UNITS.values() for name in others]
    assert len({*UNITS, *shown}) == len(UNITS) + len(shown)
    assert all(worth > 0 for others in UNITS.values() for worth in others.values())
