# SPDX-License-Identifier: MIT
"""Unit tests of the config schemas, src/forge_yade/schemas/.

They read the example configs in tests/examples/, which are laid out like
the repo's catalog/ and studies/ folders.
"""

from __future__ import annotations

import copy
import importlib
import math
import pkgutil
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from forge_yade import schemas
from forge_yade.schemas.base import Model
from forge_yade.schemas.catalog import (
    Frictional,
    Growth,
    Material,
    PackingRecipe,
    Platens,
    Specimen,
    UniaxialCompression,
)
from forge_yade.schemas.run_directory import Failure, RunProvenance
from forge_yade.schemas.study import StudyConfig

if TYPE_CHECKING:
    from collections.abc import Iterator

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

# The schema of each catalog folder.
CATALOG: dict[str, type[Model]] = {
    "materials": Material,
    "packings": PackingRecipe,
    "specimens": Specimen,
    "protocols": UniaxialCompression,
}
SCHEMAS = [*CATALOG.values(), StudyConfig]

MATERIAL = EXAMPLES / "catalog/materials/cc-400-cpm.toml"
PACKING = EXAMPLES / "catalog/packings/cube-50mm.toml"
SPECIMEN = EXAMPLES / "catalog/specimens/cube-50mm.toml"
PROTOCOL = EXAMPLES / "catalog/protocols/uniaxial-compression.toml"
SWEEP = EXAMPLES / "studies/density-sweep/study.toml"
LISTED = EXAMPLES / "studies/rate-check/study.toml"


def examples() -> list[tuple[type[Model], Path]]:
    """Return every example config, with its schema."""
    found = [
        (CATALOG[path.parent.name], path)
        for path in sorted((EXAMPLES / "catalog").glob("*/*.toml"))
    ]
    found += [
        (StudyConfig, path)
        for path in sorted((EXAMPLES / "studies").glob("*/study.toml"))
    ]
    return found


def read(path: Path) -> dict[str, Any]:
    """Return a TOML file's contents."""
    return tomllib.loads(path.read_text(encoding="utf-8"))


# Passed as a value to `changed`, removes the key.
DELETE = object()


def changed(path: Path, dotted: str, value: object) -> dict[str, Any]:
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


def errors(schema: type[Model], data: dict[str, Any]) -> list[str]:
    """Return the types of the errors that validating the data raises."""
    with pytest.raises(ValidationError) as raised:
        schema.model_validate(data)
    return [error["type"] for error in raised.value.errors()]


@pytest.mark.req("ARCH-10", "EXP-1")
@pytest.mark.parametrize(
    ("schema", "path"),
    examples(),
    ids=[str(path.relative_to(EXAMPLES)) for _, path in examples()],
)
def test_every_example_config_is_valid(schema: type[Model], path: Path) -> None:
    """The examples stand for real configs, so each must validate."""
    schema.model_validate(read(path))


@pytest.mark.req("ARCH-10")
def test_every_schema_has_an_example() -> None:
    """So no schema goes untried by the test above."""
    assert {schema for schema, _ in examples()} == set(SCHEMAS)


@pytest.mark.req("EXP-1")
@pytest.mark.parametrize(
    ("schema", "path", "dotted"),
    [
        (Material, MATERIAL, "colour"),
        (Material, MATERIAL, "origin.year"),
        (PackingRecipe, PACKING, "shape.colour"),
        (PackingRecipe, PACKING, "particles.colour"),
        (PackingRecipe, PACKING, "method.colour"),
        (PackingRecipe, PACKING, "method.numerics.colour"),
        (PackingRecipe, PACKING, "method.contacts.colour"),
        (Specimen, SPECIMEN, "colour"),
        (UniaxialCompression, PROTOCOL, "colour"),
        (UniaxialCompression, PROTOCOL, "platens.colour"),
        (StudyConfig, SWEEP, "colour"),
        (StudyConfig, SWEEP, "study.colour"),
        (StudyConfig, SWEEP, "study.computing.colour"),
        (StudyConfig, SWEEP, "base.colour"),
        (StudyConfig, SWEEP, "base.numerics.colour"),
    ],
)
def test_an_unknown_key_is_an_error(
    schema: type[Model], path: Path, dotted: str
) -> None:
    """At every level of every schema."""
    assert errors(schema, changed(path, dotted, "red")) == ["extra_forbidden"]


@pytest.mark.req("EXP-1")
@pytest.mark.parametrize(
    ("schema", "path", "dotted", "value"),
    [
        (Material, MATERIAL, "young", "1.2e9"),
        (Material, MATERIAL, "young", True),
        (Material, MATERIAL, "contact_model", "hertz-mindlin"),
        (Material, MATERIAL, "origin.references", "doi:10.0000/made-up"),
        (PackingRecipe, PACKING, "shape.dimensions", 0.05),
        (PackingRecipe, PACKING, "shape.dimensions", [0.05, 0.05]),
        (PackingRecipe, PACKING, "method.kind", "random-dense-pack"),
        (PackingRecipe, PACKING, "method.growth_steps", 60.0),
        (Specimen, SPECIMEN, "packing", "../cube-50mm"),
        (UniaxialCompression, PROTOCOL, "max_steps", 2.0e6),
        (StudyConfig, SWEEP, "study.replicates", 14.0),
        (StudyConfig, SWEEP, "study.replicates", True),
        (StudyConfig, SWEEP, "study.key_metrics", "peak_stress"),
        (StudyConfig, SWEEP, "base.overrides", {"strain_rate": -0.05}),
    ],
)
def test_a_wrong_type_or_form_is_an_error(
    schema: type[Model], path: Path, dotted: str, value: object
) -> None:
    """Values are never converted to fit, apart from integers into floats."""
    assert errors(schema, changed(path, dotted, value))


@pytest.mark.req("EXP-1")
@pytest.mark.parametrize(
    ("schema", "path", "dotted", "value"),
    [
        (Material, MATERIAL, "young", 0.0),
        (Material, MATERIAL, "interaction_radius", 0.9),
        (Material, MATERIAL, "friction_angle", math.pi / 2),
        (PackingRecipe, PACKING, "particles.relative_spread", 1.0),
        (PackingRecipe, PACKING, "method.solid_fraction", 1.0),
        (PackingRecipe, PACKING, "method.start_scale", 1.0),
        (PackingRecipe, PACKING, "method.max_unbalanced", 0.0),
        (PackingRecipe, PACKING, "method.numerics.damping", 1.0),
        (PackingRecipe, PACKING, "method.contacts.young", 0.0),
        (PackingRecipe, PACKING, "method.contacts.friction_angle", math.pi / 2),
        (UniaxialCompression, PROTOCOL, "strain_rate", 0.05),
        (UniaxialCompression, PROTOCOL, "stop_after_peak", 1.0),
        (UniaxialCompression, PROTOCOL, "seating_strain", 0.0),
        (UniaxialCompression, PROTOCOL, "platens.young", 0.0),
        (UniaxialCompression, PROTOCOL, "platens.poisson", -0.1),
        (UniaxialCompression, PROTOCOL, "platens.friction_angle", math.pi / 2),
        (StudyConfig, SWEEP, "study.replicates", 0),
        (StudyConfig, SWEEP, "base.numerics.threads", 0),
    ],
)
def test_a_value_out_of_its_range_is_an_error(
    schema: type[Model], path: Path, dotted: str, value: object
) -> None:
    """Each schema states the range its values can take."""
    assert errors(schema, changed(path, dotted, value))


@pytest.mark.req("DATA-6")
def test_an_integer_in_a_float_field_reads_as_a_float() -> None:
    """So `1` and `1.0` give the same resolved inputs, and the same ID."""
    written = read(MATERIAL)["young"]
    assert type(written) is int
    material = Material.model_validate(read(MATERIAL))
    assert type(material.young) is float
    assert material.young == written


@pytest.mark.req("DATA-6")
@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_nan_and_infinity_are_refused(value: float) -> None:
    """TOML can write them, but no ID can hold them."""
    assert errors(Material, changed(MATERIAL, "young", value)) == ["finite_number"]


def numbers_without_unit(node: object, where: str, *, unit: bool) -> Iterator[str]:
    """Yield the JSON-schema numbers under a node that no unit covers."""
    if isinstance(node, dict):
        unit = unit or "unit" in node
        if node.get("type") in {"number", "integer"} and not unit:
            yield where
        for key, value in node.items():
            yield from numbers_without_unit(value, f"{where}/{key}", unit=unit)
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from numbers_without_unit(value, f"{where}/{i}", unit=unit)


def every_model() -> list[type[Model]]:
    """Return every model of every module in forge_yade.schemas, by name."""
    for module in pkgutil.iter_modules(schemas.__path__):
        importlib.import_module(f"{schemas.__name__}.{module.name}")
    found: dict[str, type[Model]] = {}
    todo: list[type[Model]] = [Model]
    while todo:
        for subclass in todo.pop().__subclasses__():
            todo.append(subclass)
            if subclass.__module__.startswith(f"{schemas.__name__}."):
                found[subclass.__qualname__] = subclass
    return [found[name] for name in sorted(found)]


@pytest.mark.req("EXP-2")
@pytest.mark.parametrize("schema", every_model(), ids=lambda schema: schema.__name__)
def test_every_number_declares_its_unit(schema: type[Model]) -> None:
    """SI units, or 1 for a dimensionless number; the reference shows them."""
    found = schema.model_json_schema()
    assert list(numbers_without_unit(found, "#", unit=False)) == []


@pytest.mark.req("EXP-2")
def test_the_unit_check_covers_every_schema() -> None:
    """It finds the models of each module itself, so none can be left out."""
    assert {StudyConfig, Material, RunProvenance, Failure} <= set(every_model())


@pytest.mark.req("EXP-2")
def test_the_unit_check_finds_a_number_without_a_unit() -> None:
    """The check above, on a made-up schema with one unit missing."""
    made_up = {
        "properties": {"a": {"type": "number", "unit": "m"}, "b": {"type": "integer"}}
    }
    assert list(numbers_without_unit(made_up, "#", unit=False)) == ["#/properties/b"]


@pytest.mark.req("CONCEPT-3")
@pytest.mark.parametrize(
    "value",
    [DELETE, [], ["cc-400-cpm", "cc-600-cpm"]],
    ids=["none", "an empty list", "two"],
)
def test_a_specimen_has_exactly_one_material(value: object) -> None:
    """Pores are voids, not a material; several materials come later."""
    assert errors(Specimen, changed(SPECIMEN, "material", value))


@pytest.mark.req("ARCH-3")
@pytest.mark.parametrize(
    "dotted",
    [
        *(f"method.{name}" for name in Growth.model_fields),
        *(f"method.contacts.{name}" for name in Frictional.model_fields),
        "method.numerics.time_step_factor",
        "method.numerics.damping",
    ],
)
def test_every_setting_of_the_packing_method_is_required(dotted: str) -> None:
    """So no default in our code can change a packing (decision 0009).

    Only the number of threads has one: one, as REPRO-5 asks.
    """
    assert errors(PackingRecipe, changed(PACKING, dotted, DELETE)) == ["missing"]


@pytest.mark.req("ARCH-3")
@pytest.mark.parametrize(
    "dotted",
    [
        *(n for n in UniaxialCompression.model_fields if n != "seating_strain"),
        *(f"platens.{name}" for name in Platens.model_fields),
    ],
)
def test_every_setting_of_the_protocol_is_required(dotted: str) -> None:
    """So no default in our code can change a run (decision 0011).

    Runs made before decision 0016 have no `seating_strain`, so the schema
    can't require it. Loading a study does (test_config.py).
    """
    deleted = changed(PROTOCOL, dotted, DELETE)
    assert errors(UniaxialCompression, deleted) == ["missing"]


@pytest.mark.req("EXP-1")
def test_the_specimen_is_seated_before_the_test_stops() -> None:
    """Otherwise `stop_after_peak` could never apply (decision 0016)."""
    stop = read(PROTOCOL)["stop_strain"]
    with pytest.raises(ValidationError, match="stop_strain before seating_strain"):
        UniaxialCompression.model_validate(changed(PROTOCOL, "seating_strain", stop))
    UniaxialCompression.model_validate(changed(PROTOCOL, "seating_strain", stop / 2))


@pytest.mark.req("EXP-11")
def test_the_packing_growth_fits_in_its_step_limit() -> None:
    """Growth steps times relaxation steps, before the final relaxation."""
    growth = read(PACKING)["method"]
    limit = growth["growth_steps"] * growth["relax_steps"]
    with pytest.raises(ValidationError, match="would reach max_steps"):
        PackingRecipe.model_validate(changed(PACKING, "method.max_steps", limit))
    PackingRecipe.model_validate(changed(PACKING, "method.max_steps", limit + 1))


@pytest.mark.req("EXP-3")
def test_a_study_sweeps_or_lists_its_variations_not_both() -> None:
    """Either way, the variations are defined once."""
    both = changed(SWEEP, "variations", [{"protocol.strain_rate": -0.005}])
    with pytest.raises(ValidationError, match="not both"):
        StudyConfig.model_validate(both)


@pytest.mark.req("EXP-3")
def test_a_study_with_neither_runs_its_base_alone() -> None:
    """No sweep and no list: one variation, the base configuration."""
    study = StudyConfig.model_validate(changed(SWEEP, "sweep", DELETE))
    assert study.sweep == {}
    assert study.variations is None


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize(
    "metric",
    [
        {"name": "peak_stress", "margin": 0.05},
        {"name": "peak_stress", "margin": 0.05, "reason": ""},
    ],
    ids=["no reason", "an empty reason"],
)
def test_a_margin_other_than_the_default_needs_a_reason(metric: object) -> None:
    """Only a table sets a margin, and the table needs its reason."""
    assert errors(StudyConfig, changed(SWEEP, "study.key_metrics", [metric]))


@pytest.mark.req("REPRO-6")
def test_a_key_metric_is_listed_once() -> None:
    """A metric can't have two margins."""
    metrics = ["peak_stress", {"name": "peak_stress", "margin": 0.05, "reason": "x"}]
    with pytest.raises(ValidationError, match="listed once"):
        StudyConfig.model_validate(changed(SWEEP, "study.key_metrics", metrics))


@pytest.mark.req("ENV-7")
def test_a_study_states_its_computing_needs() -> None:
    """Core time, memory per run and disk, before anything runs."""
    assert errors(StudyConfig, changed(SWEEP, "study.computing", DELETE)) == ["missing"]
