# SPDX-License-Identifier: MIT
"""Unit tests of variations' labels, src/forge_yade/config/labels.py.

They read the example configs in tests/examples/, as test_config.py does.
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.config.catalog import Catalog
from forge_yade.config.labels import BASE, LABELS, labels, variation_label
from forge_yade.config.study import PARTS, Variation, resolve
from forge_yade.schemas.catalog import Material, PackingRecipe, Specimen
from forge_yade.schemas.plugins import UNITS
from forge_yade.schemas.study import Numerics, StudyConfig

if TYPE_CHECKING:
    from collections.abc import Iterator

    from pydantic import JsonValue

    from forge_yade.schemas.base import Model

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LISTED = EXAMPLES / "studies/rate-check/study.toml"
KIND = Catalog(EXAMPLES).kind_of_test("uniaxial-compression")

SCHEMAS: dict[str, type[Model]] = {
    "specimen": Specimen,
    "packing": PackingRecipe,
    "material": Material,
    "numerics": Numerics,
}
"""The schema of each part that a study can set, but for the protocol: a test's
settings are its plugin's."""


def settings(part: str) -> dict[str, str]:
    """Return each setting of a part, by its dotted path, with its unit."""
    whole = SCHEMAS[part].model_json_schema()

    def leaves(node: dict[str, Any], path: str) -> Iterator[tuple[str, str]]:
        if "$ref" in node:
            node = whole["$defs"][node["$ref"].rpartition("/")[2]]
        if "properties" in node:
            for name, inner in node["properties"].items():
                yield from leaves(inner, f"{path}.{name}")
        else:
            yield path, node.get("items", node).get("unit", "1")

    return dict(leaves(whole, part))


def varied(*variations: dict[str, JsonValue]) -> list[Variation]:
    """Return these variations of an example study, resolved."""
    data = tomllib.loads(LISTED.read_text(encoding="utf-8"))
    config = StudyConfig.model_validate({**data, "variations": list(variations)})
    return resolve(config, Catalog(EXAMPLES), "studies/test/study.toml")


@pytest.mark.req("APP-8", "EXP-2")
def test_every_setting_that_a_study_can_vary_has_a_label() -> None:
    """With the unit that its schema declares, and none that isn't a setting."""
    assert {*SCHEMAS, "protocol"} == set(PARTS)
    expected = {"protocol.loading": "1"}
    for part in SCHEMAS:
        expected |= settings(part)
    assert {path: about.unit for path, about in LABELS.items()} == expected


@pytest.mark.req("APP-8", "EXP-2")
def test_each_label_is_its_settings_own() -> None:
    """And the unit that it's shown in is one of its unit's."""
    names = [about.label for about in LABELS.values()]
    assert len(set(names)) == len(names)
    for about in LABELS.values():
        assert about.shown_in is None or about.shown_in in UNITS[about.unit]


@pytest.mark.req("APP-8")
@pytest.mark.parametrize(
    ("path", "value", "label"),
    [
        ("material.eps_crack_onset", 3.0e-4, "Cracking strain 0.03 %"),
        ("material.rel_ductility", 4.0, "Ductility 4"),
        ("material.young", 2.2345e9, "Contact stiffness 2.2345 GPa"),
        ("material.young", 1_200_000_000, "Contact stiffness 1.2 GPa"),
        ("material.density", 1890.0, "Sphere density 1,890 kg/m³"),
        # In degrees they'd have no end: four digits, or those that the study gives.
        ("material.friction_angle", 0.675, "Friction angle 38.67 deg"),
        ("material.friction_angle", 1.0471975512, "Friction angle 60 deg"),
        ("material.friction_angle", 0.0, "Friction angle 0 deg"),
        ("packing.shape.dimensions", [0.05, 0.05, 0.1], "Size 50 by 50 by 100 mm"),
        ("packing.method.max_unbalanced", 1.0e-5, "Largest unbalanced force 0.00001"),
        ("specimen.material", "cc-600-cpm", "Material cc-600-cpm"),
        ("material.origin.references", ["a", "b"], "References a, b"),
        ("numerics.threads", 4, "Threads 4"),
        # The test's own: their labels and units are in its test.toml.
        ("protocol.strain_rate", -0.05, "Strain rate -0.05 1/s"),
        ("protocol.stop_strain", -0.015, "Largest strain -1.5 %"),
        ("protocol.max_steps", 20_000_000, "Step limit 20,000,000"),
        ("protocol.platens.young", 2.0e11, "Platens: Stiffness 200 GPa"),
        # A table sets each of its settings.
        (
            "packing.particles",
            {"radius": 1.5e-3, "relative_spread": 0.3},
            "Sphere radius 1.5 mm, Sphere size spread 30 %",
        ),
    ],
)
def test_a_value_is_said_in_words(path: str, value: JsonValue, label: str) -> None:
    """With the digits that the study gives it, in the unit that people use."""
    assert variation_label({path: value}, KIND) == label


@pytest.mark.req("APP-8", "EXP-3")
def test_a_studys_variations_are_labelled_by_name() -> None:
    """Each with its values in the study's order; the names stay as they are."""
    two: dict[str, JsonValue] = {
        "protocol.strain_rate": -0.005,
        "protocol.max_steps": 20_000_000,
    }
    assert labels(varied({}, two)) == {
        "base": BASE,
        "protocol.max_steps=20000000, protocol.strain_rate=-0.005": (
            "Strain rate -0.005 1/s, Step limit 20,000,000"
        ),
    }


@pytest.mark.req("APP-8", "EXP-3")
def test_no_two_variations_look_alike() -> None:
    """If two labels would be the same, the study's names tell them apart."""
    close = varied(
        {},
        {"material.friction_angle": 0.6000000000000001},
        {"material.friction_angle": 0.6000000000000002},
    )
    names = [one.name for one in close]
    assert len(set(names)) == len(names)
    assert labels(close) == dict(zip(names, names, strict=True))
