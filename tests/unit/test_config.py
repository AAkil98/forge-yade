# SPDX-License-Identifier: MIT
"""Unit tests of loading and resolving configs, src/forge_yade/config/.

They read the example configs in tests/examples/, which are laid out like
the repo's catalog/, studies/ and papers/ folders, or a copy of them in a temporary
folder when a test breaks a file.
"""

from __future__ import annotations

import re
import shutil
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import TypeAdapter

from forge_yade.config import files
from forge_yade.config.catalog import Catalog
from forge_yade.config.files import ConfigError
from forge_yade.config.plugins import TESTS
from forge_yade.config.study import load_study, resolve, variation_name
from forge_yade.schemas.ids import canonical_json
from forge_yade.schemas.paper import PAPER_FILE, PaperConfig, PaperName
from forge_yade.schemas.study import StudyConfig
from tests.unit.kinds import COMPRESSION, copy_compression

if TYPE_CHECKING:
    from collections.abc import Callable

    from pydantic import JsonValue

    from forge_yade.config.study import Variation

REPO = Path(__file__).resolve().parents[2]
EXAMPLES = REPO / "tests" / "examples"
SWEEP = EXAMPLES / "studies/density-sweep/study.toml"
LISTED = EXAMPLES / "studies/rate-check/study.toml"

# What messages call the studies these tests resolve from data, not files.
SHOWN = "studies/test/study.toml"


def read(path: Path) -> dict[str, Any]:
    """Return a TOML file's contents."""
    return tomllib.loads(path.read_text(encoding="utf-8"))


def base_only(overrides: dict[str, Any]) -> dict[str, Any]:
    """Return the sweep example without its sweep, and with these overrides."""
    data = read(SWEEP)
    del data["sweep"]
    data["base"]["overrides"] = overrides
    return data


def resolved(data: dict[str, Any]) -> list[Variation]:
    """Return the variations of a study given as data."""
    return resolve(StudyConfig.model_validate(data), Catalog(EXAMPLES), SHOWN)


def problems(data: dict[str, Any]) -> list[str]:
    """Return the problems that resolving a study given as data finds."""
    with pytest.raises(ConfigError) as raised:
        resolved(data)
    return str(raised.value).splitlines()


def load_every_config(root: Path) -> list[str]:
    """Load every catalog entry, study and paper under `root`; return their paths."""
    catalog = Catalog(root)
    entries = sorted((root / "catalog").glob("*/*.toml"))
    for path in entries:
        catalog.entry(path.parent.name, path.stem)
    studies = sorted((root / "studies").glob("*/study.toml"))
    for path in studies:
        load_study(root, path.parent.name, catalog)
    for path in sorted((root / TESTS).glob("*/")):
        catalog.kind_of_test(path.name)
    papers = sorted((root / "papers").glob(f"*/{PAPER_FILE}"))
    for path in papers:
        shown = path.relative_to(root).as_posix()
        TypeAdapter(PaperName).validate_python(path.parent.name, strict=True)
        files.read(path, PaperConfig, shown)
    return [path.relative_to(root).as_posix() for path in entries + studies + papers]


@pytest.fixture
def copied(tmp_path: Path) -> Path:
    """Return a copy of the examples, for a test to break."""
    return Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))


# Tests of resolving studies, for ARCH-5.


@pytest.mark.req("ARCH-5")
def test_a_sweep_resolves_catalog_names_and_overrides() -> None:
    """§6.2's example: one variation per material, each with the base's override."""
    study = load_study(EXAMPLES, "density-sweep")
    materials = ["cc-400-cpm", "cc-600-cpm", "cc-800-cpm"]
    assert [v.values for v in study.variations] == [
        {"specimen.material": m} for m in materials
    ]
    assert [v.names.material for v in study.variations] == materials
    assert [v.material.density for v in study.variations] == [400.0, 600.0, 800.0]
    catalog = Catalog(EXAMPLES)
    for variation in study.variations:
        assert (variation.names.specimen, variation.names.packing) == (
            "cube-50mm",
            "cube-50mm",
        )
        assert variation.packing == catalog.packing("cube-50mm")
        # The example overrides the strain rate with the catalog's own value.
        assert variation.protocol == catalog.protocol("uniaxial-compression")
        assert variation.numerics == study.config.base.numerics


@pytest.mark.req("ARCH-5")
def test_a_sweep_varies_its_last_axis_fastest() -> None:
    """Every combination of the axes, in a stable order."""
    data = base_only({})
    data["sweep"] = {
        "specimen.material": ["cc-400-cpm", "cc-600-cpm"],
        "protocol.strain_rate": [-0.05, -0.005],
    }
    assert [
        (v.names.material, v.protocol.settings["strain_rate"]) for v in resolved(data)
    ] == [
        ("cc-400-cpm", -0.05),
        ("cc-400-cpm", -0.005),
        ("cc-600-cpm", -0.05),
        ("cc-600-cpm", -0.005),
    ]


@pytest.mark.req("ARCH-5")
def test_listed_variations_set_their_own_values() -> None:
    """What a variation doesn't set keeps the catalog's value."""
    first, second = load_study(EXAMPLES, "rate-check").variations
    found = [
        (v.protocol.settings["strain_rate"], v.protocol.settings["max_steps"])
        for v in (first, second)
    ]
    assert found == [(-0.05, 2_000_000), (-0.005, 20_000_000)]
    assert (first.numerics.threads, second.numerics.threads) == (2, 2)


@pytest.mark.req("ARCH-5")
@pytest.mark.parametrize(
    ("path", "value", "get"),
    [
        ("specimen.material", "cc-600-cpm", lambda v: v.names.material),
        ("packing.particles.radius", 3.0e-3, lambda v: v.packing.particles.radius),
        (
            "packing.shape.dimensions",
            [0.1, 0.1, 0.2],
            lambda v: v.packing.shape.dimensions,
        ),
        ("material.young", 2.0e9, lambda v: v.material.young),
        (
            "material.origin.references",
            ["doi:10.0000/other"],
            lambda v: v.material.origin.references,
        ),
        ("protocol.strain_rate", -0.01, lambda v: v.protocol.settings["strain_rate"]),
        ("numerics.damping", 0.1, lambda v: v.numerics.damping),
        ("numerics.threads", 4, lambda v: v.numerics.threads),
    ],
)
def test_an_override_sets_a_value_in_any_part(
    path: str, value: object, get: Callable[[Variation], object]
) -> None:
    """Without a sweep or a list, the study has one variation: the base."""
    (variation,) = resolved(base_only({path: value}))
    assert variation.values == {}
    assert get(variation) == value


@pytest.mark.req("ARCH-5", "EXP-1")
def test_an_integer_sets_a_float_parameter_as_a_float() -> None:
    """As in a catalog entry, so that `1` and `1.0` give the same value."""
    (variation,) = resolved(base_only({"material.young": 2_000_000_000}))
    assert isinstance(variation.material.young, float)


# Tests of naming variations, for EXP-3.


@pytest.mark.req("EXP-3")
def test_each_variation_is_named_from_its_values() -> None:
    """Readable, and the same each time the study is loaded."""
    assert [v.name for v in load_study(EXAMPLES, "density-sweep").variations] == [
        "specimen.material=cc-400-cpm",
        "specimen.material=cc-600-cpm",
        "specimen.material=cc-800-cpm",
    ]
    assert [v.name for v in load_study(EXAMPLES, "rate-check").variations] == [
        "protocol.strain_rate=-0.05",
        "protocol.max_steps=20000000, protocol.strain_rate=-0.005",
    ]


@pytest.mark.req("EXP-3")
def test_a_study_without_variations_has_one_named_base() -> None:
    """Its base configuration, which sets nothing of its own."""
    (variation,) = resolved(base_only({"protocol.strain_rate": -0.01}))
    assert variation.name == "base"


@pytest.mark.req("EXP-3")
def test_a_variations_name_doesnt_depend_on_the_order_of_its_values() -> None:
    """A config may list a variation's values in any order."""
    data = read(LISTED)
    data["variations"][1] = dict(reversed(data["variations"][1].items()))
    names = [v.name for v in load_study(EXAMPLES, "rate-check").variations]
    assert [v.name for v in resolved(data)] == names


@pytest.mark.req("EXP-3")
def test_a_variations_name_writes_values_of_every_kind() -> None:
    """Strings bare, and numbers, lists and tables as compact JSON."""
    values: dict[str, JsonValue] = {
        "packing.shape.dimensions": [0.1, 0.1, 0.2],
        "numerics.threads": 4,
        "specimen.material": "cc-600-cpm",
        "material.origin": {"kind": "literature", "references": ["doi:10.0000/x"]},
    }
    assert variation_name(values) == (
        'material.origin={"kind":"literature","references":["doi:10.0000/x"]},'
        " numerics.threads=4,"
        " packing.shape.dimensions=[0.1,0.1,0.2],"
        " specimen.material=cc-600-cpm"
    )


@pytest.mark.req("EXP-3")
@pytest.mark.parametrize(
    ("sweep", "variations", "name"),
    [
        (
            {"specimen.material": ["cc-400-cpm", "cc-600-cpm", "cc-400-cpm"]},
            None,
            "specimen.material=cc-400-cpm",
        ),
        (
            {},
            [{"protocol.strain_rate": -0.05}, {"protocol.strain_rate": -0.05}],
            "protocol.strain_rate=-0.05",
        ),
    ],
    ids=["a sweep value listed twice", "a variation listed twice"],
)
def test_a_variation_defined_twice_is_an_error(
    sweep: dict[str, Any], variations: list[dict[str, Any]] | None, name: str
) -> None:
    """It would be the same variation, with the same runs."""
    data = base_only({})
    data["sweep"] = sweep
    if variations is not None:
        data["variations"] = variations
    assert problems(data) == [
        f"{SHOWN}: variation {name!r} is defined twice; define each once (EXP-3)"
    ]


# Tests of what a study can't do, for EXP-1 and ARCH-5.


@pytest.mark.req("EXP-1")
@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        ("protocol.strain_rat", -0.05, "no such parameter"),
        ("packing.particles.radius.mean", 1.0e-3, "no such parameter"),
        ("structure.pores", 0.3, "a path starts with specimen, packing, material"),
        ("protocol.max_steps", 2.0e7, "20000000.0 isn't a whole number"),
        ("protocol.strain_rate", "fast", "'fast' isn't a number"),
        ("protocol.strain_rate", True, "True isn't a number"),
        ("protocol.strain_rate", 0.05, "0.05 isn't below 0"),
        ("material.origin.references", [], "List should have at least 1 item"),
        ("specimen.material", "../cc-400-cpm", "String should match pattern"),
        (
            "specimen.material",
            "cc-999-cpm",
            "catalog/materials/cc-999-cpm.toml doesn't exist",
        ),
        (
            "packing.particles",
            {"radius": -1.0, "relative_spread": 0.3},
            "packing.particles.radius: Input should be greater than 0",
        ),
    ],
)
def test_a_bad_override_is_an_error(path: str, value: object, message: str) -> None:
    """Each names the study's file, the override and what's wrong with it."""
    (problem,) = problems(base_only({path: value}))
    assert problem.startswith(f"{SHOWN}: [base.overrides] {path} = {value!r}: ")
    assert message in problem


@pytest.mark.req("EXP-1")
def test_every_problem_is_listed() -> None:
    """Not only the first, so one check finds them all."""
    overrides = {"protocol.max_steps": 2.0e7, "numerics.damping": 2.0}
    first, second = problems(base_only(overrides))
    assert "protocol.max_steps" in first
    assert "numerics.damping" in second


@pytest.mark.req("EXP-1")
def test_a_bad_sweep_value_is_reported_once() -> None:
    """Every combination with it fails, but the problem is the same one."""
    data = base_only({})
    data["sweep"] = {
        "specimen.material": ["cc-400-cpm", "cc-600-cpm", "cc-800-cpm"],
        "protocol.strain_rate": [-0.05, 0.05],
    }
    assert problems(data) == [
        f"{SHOWN}: [sweep] protocol.strain_rate = 0.05: 0.05 isn't below 0"
    ]


@pytest.mark.req("EXP-1")
def test_a_bad_listed_variation_is_named() -> None:
    """By its position in the list, counted from 1."""
    data = read(LISTED)
    data["variations"][1]["protocol.max_steps"] = 2.0e7
    (problem,) = problems(data)
    setting = "variation 2 protocol.max_steps = 20000000.0"
    assert problem.startswith(f"{SHOWN}: {setting}: ")


@pytest.mark.req("EXP-3", "REPRO-6")
@pytest.mark.parametrize(
    "metric",
    ["toughness", {"name": "toughness", "margin": 0.05, "reason": "made up"}],
    ids=["default margin", "own margin"],
)
def test_a_key_metric_that_doesnt_exist_is_an_error(metric: JsonValue) -> None:
    """It's named by its position in the list, with the metrics there are."""
    data = base_only({})
    data["study"]["key_metrics"] = ["peak_stress", metric]
    (problem,) = problems(data)
    assert problem == (
        f"{SHOWN}: study.key_metrics.2: no metric 'toughness'; uniaxial-compression"
        " has peak_stress, strain_at_peak, elastic_modulus"
    )


@pytest.mark.req("EXP-1", "EXP-3")
def test_a_bad_key_metric_is_listed_with_the_other_problems() -> None:
    """One variation that resolves is enough to know the metrics there are."""
    data = read(LISTED)
    data["study"]["key_metrics"] = ["toughness"]
    data["variations"][1]["protocol.max_steps"] = 2.0e7
    first, second = problems(data)
    assert "variation 2 protocol.max_steps" in first
    assert second.startswith(f"{SHOWN}: study.key_metrics.1: no metric 'toughness'")


@pytest.mark.req("ARCH-5")
@pytest.mark.parametrize(
    ("overrides", "sweep"),
    [
        ({"protocol.strain_rate": -0.05}, {"protocol.strain_rate": [-0.005]}),
        (
            {
                "packing.particles": {"radius": 3.0e-3, "relative_spread": 0.3},
                "packing.particles.radius": 2.0e-3,
            },
            {},
        ),
    ],
    ids=["in the base and a sweep", "a table and a value inside it"],
)
def test_a_parameter_is_set_in_one_place(
    overrides: dict[str, Any], sweep: dict[str, Any]
) -> None:
    """Otherwise one setting would silently replace the other."""
    data = base_only(overrides)
    data["sweep"] = sweep
    (problem,) = problems(data)
    assert problem.endswith("each parameter is set in one place only")


@pytest.mark.req("ARCH-5")
@pytest.mark.parametrize(
    ("key", "name", "shown"),
    [
        ("specimen", "sphere", "catalog/specimens/sphere.toml"),
        ("protocol", "shear", "catalog/protocols/shear.toml"),
    ],
)
def test_an_unknown_catalog_name_is_an_error(key: str, name: str, shown: str) -> None:
    """Named with what named it."""
    data = base_only({})
    data["base"][key] = name
    assert problems(data) == [
        f"{SHOWN}: [base] {key} = {name!r}: {shown} doesn't exist"
    ]


@pytest.mark.req("EXP-1")
def test_a_bad_catalog_entry_is_named_with_the_study_that_uses_it(
    copied: Path,
) -> None:
    """The entry's own file, and the setting that chose it."""
    material = copied / "catalog/materials/cc-600-cpm.toml"
    material.write_text(
        material.read_text().replace("young = 2.5e9", 'young = "2.5e9"')
    )
    with pytest.raises(ConfigError) as raised:
        load_study(copied, "density-sweep")
    study, setting = "studies/density-sweep/study.toml", "[sweep] specimen.material"
    expected = (
        f"{study}: {setting} = 'cc-600-cpm': catalog/materials/cc-600-cpm.toml:"
        " young: Input should be a valid number"
    )
    assert str(raised.value).splitlines() == [expected]


@pytest.mark.req("EXP-1")
@pytest.mark.parametrize(
    ("start", "message"),
    [
        ("seed = ", "not TOML: "),
        ("[study]\ncolour = 'red'\n", "study.colour: Extra inputs are not permitted"),
    ],
    ids=["not TOML", "an unknown key"],
)
def test_a_bad_study_file_is_an_error(copied: Path, start: str, message: str) -> None:
    """Checked against its schema before anything is resolved."""
    path = copied / "studies/density-sweep/study.toml"
    path.write_text(start + path.read_text().partition("[study]\n")[2])
    shown = "studies/density-sweep/study.toml"
    with pytest.raises(ConfigError, match=f"^{re.escape(f'{shown}: {message}')}"):
        load_study(copied, "density-sweep")


# Tests of a protocol's settings, which its plugin checks (decision 0031).

PROTOCOL = "catalog/protocols/uniaxial-compression.toml"
FROM_PROTOCOL = (
    "studies/density-sweep/study.toml: [base] protocol = 'uniaxial-compression':"
    f" {PROTOCOL}: "
)


def without(copied: Path, setting: str) -> None:
    """Leave a setting out of the copied protocol."""
    path = copied / PROTOCOL
    lines = path.read_text().splitlines(keepends=True)
    kept = [line for line in lines if not line.startswith(setting)]
    assert len(kept) == len(lines) - 1
    path.write_text("".join(kept))


def protocol_problems(copied: Path) -> list[str]:
    """Return the problems of the study that uses the copied protocol."""
    with pytest.raises(ConfigError) as raised:
        load_study(copied, "density-sweep")
    lines = str(raised.value).splitlines()
    assert all(line.startswith(FROM_PROTOCOL) for line in lines)
    return [line.removeprefix(FROM_PROTOCOL) for line in lines]


@pytest.mark.req("ARCH-3", "APP-9")
@pytest.mark.parametrize("setting", ["seating_strain", "max_steps", "young"])
def test_a_setting_left_out_takes_its_default_and_is_recorded(
    copied: Path, setting: str
) -> None:
    """Every value that a run had is in its inputs, wherever it came from."""
    without(copied, setting)
    values = load_study(copied, "density-sweep").variations[0].protocol.settings
    about = COMPRESSION.about.complete({})
    if setting == "young":
        values, about = values["platens"], about["platens"]
    assert values[setting] == about[setting]


@pytest.mark.req("ARCH-3")
def test_a_study_can_set_a_setting_that_its_protocol_leaves_out(copied: Path) -> None:
    """As any other parameter, by its dotted path."""
    without(copied, "seating_strain")
    seating = -5e-4
    data = base_only({"protocol.seating_strain": seating})
    (variation,) = resolve(StudyConfig.model_validate(data), Catalog(copied), SHOWN)
    assert variation.protocol.settings["seating_strain"] == seating


@pytest.mark.req("EXP-1", "APP-9")
def test_every_problem_of_a_protocol_is_listed(copied: Path) -> None:
    """Unknown names and bad values, at both levels, each with its file."""
    path = copied / PROTOCOL
    text = path.read_text().replace("stop_after_peak = 0.7", "stop_after_peak = 1.0")
    text = text.replace("poisson = 0.3", "poisson = -0.1\ncolour = 'red'")
    path.write_text(f"weight = 1.0\n{text}")
    assert protocol_problems(copied) == [
        "weight: no such setting",
        "platens.colour: no such setting",
        "platens.poisson: -0.1 isn't at least 0",
        "stop_after_peak: 1.0 isn't below 1",
    ]


@pytest.mark.req("EXP-1", "APP-9")
@pytest.mark.parametrize(
    ("line", "problem"),
    [
        ("", "loading: it must name a kind of test"),
        ("loading = 3\n", "loading: it must name a kind of test"),
        ('loading = "torsion"\n', "loading: catalog/tests/torsion/ doesn't exist, so"),
    ],
    ids=["missing", "not a name", "unknown"],
)
def test_a_protocol_names_a_kind_of_test_that_exists(
    copied: Path, line: str, problem: str
) -> None:
    """Without it, no setting means anything."""
    path = copied / PROTOCOL
    path.write_text(
        path.read_text().replace('loading = "uniaxial-compression"\n', line)
    )
    (found,) = protocol_problems(copied)
    assert found.startswith(problem)


@pytest.mark.req("EXP-1", "APP-9")
def test_settings_that_clash_are_an_error_wherever_they_were_set(copied: Path) -> None:
    """The plugin's `problems` says that a specimen is seated before the test stops.

    Otherwise the stress after its peak could never stop it (decision 0016).
    """
    clash = "the test would reach stop_strain before seating_strain"
    stop = read(copied / PROTOCOL)["stop_strain"]
    assert problems(base_only({"protocol.seating_strain": stop})) == [
        f"{SHOWN}: protocol, once set: {clash}"
    ]
    resolved(base_only({"protocol.seating_strain": stop / 2}))
    path = copied / PROTOCOL
    path.write_text(
        path.read_text().replace("seating_strain = -1.0e-3", f"seating_strain = {stop}")
    )
    assert protocol_problems(copied) == [clash]


@pytest.mark.req("EXP-1", "APP-9")
def test_a_plugin_whose_check_fails_is_named(copied: Path) -> None:
    """Rather than ending forge with a traceback."""
    script = copy_compression(copied) / "results.py"
    script.write_text(script.read_text() + "\ndef problems(settings):\n    1 / 0\n")
    (found,) = protocol_problems(copied)
    assert found == (
        "catalog/tests/uniaxial-compression/results.py: problems failed:"
        " ZeroDivisionError: division by zero"
    )


@pytest.mark.req("DATA-6")
def test_a_whole_number_in_an_ordinary_setting_gives_the_same_protocol() -> None:
    """`-1` and `-1.0` give a run the same ID."""
    one, other = (
        resolved(base_only({"protocol.strain_rate": rate}))[0].protocol
        for rate in (-1, -1.0)
    )
    assert canonical_json(one) == canonical_json(other)


# Tests of loading every config, for ARCH-11.


@pytest.mark.req("ARCH-11")
def test_every_config_in_the_repo_loads() -> None:
    """Configs carry no version, so a schema change must update them all."""
    load_every_config(REPO)


@pytest.mark.req("ARCH-11", "ARCH-5")
def test_every_example_config_loads() -> None:
    """Each catalog entry, and each study with its variations resolved."""
    assert load_every_config(EXAMPLES) == [
        "catalog/materials/cc-400-cpm.toml",
        "catalog/materials/cc-600-cpm.toml",
        "catalog/materials/cc-800-cpm.toml",
        "catalog/packings/cube-50mm.toml",
        "catalog/protocols/uniaxial-compression.toml",
        "catalog/specimens/cube-50mm.toml",
        "studies/density-sweep/study.toml",
        "studies/rate-check/study.toml",
        "papers/demo/paper.toml",
    ]


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize(
    ("folder", "name", "message"),
    [
        ("pores", "voids", "catalog/pores: not a catalog folder"),
        (
            "packings",
            "Cube_50mm",
            "catalog/packings/Cube_50mm.toml: not a catalog name",
        ),
    ],
)
def test_a_config_forge_cant_name_is_an_error(
    copied: Path, folder: str, name: str, message: str
) -> None:
    """So no file in the catalog goes unchecked."""
    catalog = copied / "catalog"
    (catalog / folder).mkdir(exist_ok=True)
    shutil.copy(catalog / "packings/cube-50mm.toml", catalog / folder / f"{name}.toml")
    with pytest.raises(ConfigError, match=f"^{re.escape(message)}"):
        load_every_config(copied)
