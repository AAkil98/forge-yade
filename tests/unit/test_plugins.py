# SPDX-License-Identifier: MIT
"""Unit tests of a test plugin's `test.toml`, src/forge_yade/schemas/plugins.py.

The example in tests/examples/test-plugins/1/ is a made-up bending test, which
the tests break one value at a time. forge's own compression is a real one.
"""

from __future__ import annotations

import copy
import math
import tomllib
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from forge_yade.schemas.plugins import (
    LOADING,
    RUN_COLUMNS,
    SERIES_COLUMNS,
    UNITS,
    Plugin,
    Setting,
    SettingsError,
)
from tests.unit.kinds import BENDING, COMPRESSION, KIND, REPO

if TYPE_CHECKING:
    from pathlib import Path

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
def test_another_kind_of_test_is_valid() -> None:
    """Two kinds of test, since a format that has held only one is unproven."""
    assert Plugin.model_validate(read(BENDING)).name == "Three-point bending"


# Compression's test.toml: what forms, files and figures take from it.


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize(
    ("group", "name", "value", "said"),
    [
        (None, "strain_rate", 0.05, "0.05 isn't below 0"),
        (None, "strain_rate", True, "True isn't a number"),
        (None, "stop_strain", 0, "0 isn't below 0"),
        (None, "stop_after_peak", 1.0, "1.0 isn't below 1"),
        (None, "stop_after_peak", 0.0, "0.0 isn't above 0"),
        (None, "seating_strain", 0.0, "0.0 isn't below 0"),
        (None, "max_steps", 2.0e6, "2000000.0 isn't a whole number"),
        (None, "record_every", 0, "0 isn't above 0"),
        ("platens", "young", 0.0, "0.0 isn't above 0"),
        ("platens", "poisson", -0.1, "-0.1 isn't at least 0"),
        ("platens", "friction_angle", math.pi / 2, "isn't below 1.57"),
    ],
)
def test_compressions_settings_keep_their_limits(
    group: str | None, name: str, value: object, said: str
) -> None:
    """Those that decisions 0011 and 0016 gave them."""
    given = {name: value} if group is None else {group: {name: value}}
    with pytest.raises(SettingsError) as raised:
        COMPRESSION.about.complete(given)
    ((where, what),) = raised.value.problems
    assert where == ((name,) if group is None else (group, name))
    assert said in what


@pytest.mark.req("APP-9", "ARCH-3")
def test_compressions_defaults_are_the_catalogs_protocol() -> None:
    """So the plugin alone gives the test that M1's studies ran."""
    protocol = read(REPO / f"catalog/protocols/{KIND}.toml")
    assert {LOADING: KIND, **COMPRESSION.about.complete({})} == protocol


@pytest.mark.req("APP-9", "DATA-5", "EXP-2")
def test_compressions_files_keep_their_columns() -> None:
    """The stored runs and results have them, with these units."""
    about = COMPRESSION.about
    assert [(column.name, column.unit) for column in about.series_columns()] == [
        ("step", "1"),
        ("time", "s"),
        ("axial_strain", "1"),
        ("axial_stress", "Pa"),
    ]
    assert [(column.name, column.unit) for column in about.result_columns()] == [
        ("peak_stress", "Pa"),
        ("strain_at_peak", "1"),
        ("elastic_modulus", "Pa"),
    ]


@pytest.mark.req("APP-9")
def test_a_group_must_be_a_table() -> None:
    """The message says where, as for any other setting."""
    with pytest.raises(SettingsError, match=r"platens: 3 isn't a table of settings"):
        COMPRESSION.about.complete({"platens": 3})


@pytest.mark.req("APP-9")
def test_a_quantity_knows_the_size_of_the_unit_its_shown_in() -> None:
    """Its own unit if it names no other."""
    measures = Plugin.model_validate(read(BENDING)).measures
    assert [(m.shown, m.size) for m in measures.values()] == [("mm", 1e-3), ("N", 1.0)]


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
