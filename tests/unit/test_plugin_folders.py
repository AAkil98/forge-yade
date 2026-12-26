# SPDX-License-Identifier: MIT
"""Unit tests of reading a test plugin's folder, src/forge_yade/config/plugins.py.

They read forge's own compression, and made-up plugins in temporary folders,
which stand for a user's (docs/interfaces/test-plugin.md).
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

import pytest

from forge_yade.config.catalog import Catalog
from forge_yade.config.files import ConfigError
from forge_yade.config.plugins import OWN, TESTS, read_kind
from forge_yade.schemas.plugins import ScriptError
from tests.unit.kinds import (
    KIND,
    LOADING,
    REPO,
    RESULTS,
    copy_compression,
    write_bending,
)

if TYPE_CHECKING:
    from pathlib import Path

BOX = {"kind": "box", "dimensions": [0.04, 0.04, 0.16]}
FAILS = "raise RuntimeError('it ran')\n"
"""What makes a script fail as soon as it runs."""


def refused(folder: Path) -> list[str]:
    """Return what's said of a plugin that can't be used."""
    with pytest.raises(ConfigError) as raised:
        read_kind(folder, "a-test")
    return str(raised.value).splitlines()


@pytest.mark.req("APP-9")
def test_forges_own_tests_and_a_users_load_through_the_same_code(
    tmp_path: Path,
) -> None:
    """One from the project's folder, and forge's own where it has none."""
    folder = write_bending(tmp_path)
    catalog = Catalog(tmp_path)
    theirs, ours = catalog.kind_of_test(folder.name), catalog.kind_of_test(KIND)
    assert (theirs.folder, ours.folder) == (folder, OWN / KIND)
    assert theirs.about.name == "Three-point bending"
    assert ours.about.name == "Uniaxial compression"


@pytest.mark.req("APP-9")
def test_a_projects_own_plugin_comes_before_forges(tmp_path: Path) -> None:
    """So a project can keep the version that its runs were made with (0032)."""
    folder = copy_compression(tmp_path)
    assert Catalog(tmp_path).kind_of_test(KIND).folder == folder


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("torsion", f"{TESTS}/torsion/ doesn't exist, so there's no such kind of test"),
        ("../materials", f"{TESTS}/../materials: not a catalog name"),
    ],
)
def test_a_kind_of_test_that_isnt_there_is_an_error(name: str, message: str) -> None:
    """And a name can't lead out of the folder."""
    with pytest.raises(ConfigError, match=message):
        Catalog(REPO).kind_of_test(name)


@pytest.mark.req("APP-36")
def test_a_test_is_described_without_running_its_scripts(tmp_path: Path) -> None:
    """Someone can look at a test they were sent before trusting it."""
    folder = write_bending(tmp_path, LOADING + FAILS, RESULTS + FAILS)
    kind = read_kind(folder, "a-test")
    assert list(kind.about.settings) == ["span", "speed", "max_steps"]
    # Both would have failed: results.py does, once it's asked for something.
    with pytest.raises(ScriptError, match="results failed: RuntimeError: it ran"):
        kind.results({"force": [1.0]}, {"span": 0.1}, BOX)


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize("name", ["test.toml", "loading.py", "results.py"])
def test_a_plugin_without_one_of_its_files_is_refused(
    tmp_path: Path, name: str
) -> None:
    """The message names the file."""
    folder = write_bending(tmp_path)
    (folder / name).unlink()
    assert refused(folder) == [f"a-test/{name}: missing; a test plugin has three files"]


@pytest.mark.req("APP-9", "EXP-1")
def test_a_bad_test_toml_is_named(tmp_path: Path) -> None:
    """With the key that's wrong, as in any config."""
    folder = write_bending(tmp_path, about='format = "test-plugin/1"\ncolour = 1\n')
    found = refused(folder)
    assert "a-test/test.toml: colour: Extra inputs are not permitted" in found
    assert all(line.startswith("a-test/test.toml: ") for line in found)


# What a plugin's scripts may do, for APP-37.


@pytest.mark.req("APP-37", "ARCH-1")
@pytest.mark.parametrize(
    ("imports", "module"),
    [
        ("import yade", "yade"),
        ("from yade import utils", "yade"),
        ("import forge_yade.sim.scene", "forge_yade.sim.scene"),
        ("import scipy.stats", "scipy.stats"),
        ("from . import loading", "."),
        ("import loading", "loading"),
        ("def f():\n    import yade", "yade"),
        ("try:\n    import yade\nexcept ImportError:\n    pass", "yade"),
    ],
)
def test_results_may_not_import_yade_forge_or_another_file(
    tmp_path: Path, imports: str, module: str
) -> None:
    """Wherever the import is written: it runs without YADE, on one file alone."""
    folder = write_bending(tmp_path, results=f"{RESULTS}\n{imports}\n")
    (problem,) = refused(folder)
    assert problem.startswith("a-test/results.py: line ")
    assert f": imports {module}; besides Python's standard library" in problem
    assert problem.endswith("it may import only numpy")


@pytest.mark.req("APP-37", "ARCH-4", "CONCEPT-2")
@pytest.mark.parametrize(
    ("imports", "module"),
    [
        ("from forge_yade.sim import contact_models", "forge_yade.sim"),
        ("from forge_yade.sim.contact_models import cpm", None),
        ("import forge_yade.cli", "forge_yade.cli"),
        ("import results", "results"),
    ],
)
def test_loading_may_not_import_a_contact_model_or_the_rest_of_forge(
    tmp_path: Path, imports: str, module: str | None
) -> None:
    """Its code would reach runs without counting in their fingerprint."""
    folder = write_bending(tmp_path, loading=f"{imports}\n{LOADING}")
    (problem,) = refused(folder)
    module = module or "forge_yade.sim.contact_models"
    assert problem.startswith(f"a-test/loading.py: line 1: imports {module}; besides")


@pytest.mark.req("APP-37")
def test_what_the_contract_allows_is_accepted(tmp_path: Path) -> None:
    """And an import that only type checkers read can be of anything."""
    loading = """\
from __future__ import annotations
import math, typing
import numpy as np
from typing import TYPE_CHECKING
from yade.wrapper import Omega
from forge_yade.sim.scene import spheres
from forge_yade.sim import scene
if TYPE_CHECKING:
    from forge_yade.sim.loading import Run
if typing.TYPE_CHECKING:
    from forge_yade.cli import main
"""
    results = "import statistics\nfrom numpy.linalg import norm\n"
    read_kind(write_bending(tmp_path, loading + LOADING, results + RESULTS), "a-test")


@pytest.mark.req("APP-9", "EXP-1")
@pytest.mark.parametrize(
    ("source", "problem"),
    [
        ("def loads(omega, settings, run): ...\n", "it defines no function load"),
        ("def load(:\n", "not Python: invalid syntax"),
    ],
)
def test_a_script_without_its_function_is_refused(
    tmp_path: Path, source: str, problem: str
) -> None:
    """Before a simulation is started, rather than once it needs the function."""
    (found,) = refused(write_bending(tmp_path, loading=source))
    assert found.startswith(f"a-test/loading.py: {problem}")


@pytest.mark.req("APP-8", "APP-9")
def test_no_part_of_forge_names_a_kind_of_test() -> None:
    """So a test that's added needs no change to forge (contract, first section)."""
    kinds = {path.name for path in OWN.iterdir() if path.is_dir()}
    assert KIND in kinds
    named = set()
    for path in sorted((REPO / "src/forge_yade").rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        documentation = {
            id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)
        }
        named |= {
            (path.name, node.value)
            for node in ast.walk(tree)
            if isinstance(node, ast.Constant)
            and node.value in kinds
            and id(node) not in documentation
        }
    assert named == set()


# Running results.py.


@pytest.mark.req("APP-9", "CAL-2")
def test_results_are_computed_from_the_curve_the_settings_and_the_shape(
    tmp_path: Path,
) -> None:
    """In `test.toml`'s order, each a float."""
    kind = read_kind(write_bending(tmp_path), "a-test")
    curve = {"deflection": [0, 1], "force": [0, 6]}
    found = kind.results(curve, {"span": 0.1}, BOX)
    assert found == {"bending_strength": pytest.approx(6 * 0.1 / 0.04)}


@pytest.mark.req("APP-9")
@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("return {}", "results returned , not bending_strength"),
        ("return {'strength': 1.0}", "results returned strength, not bending_str"),
        ("return 1.0", "results returned 1.0, not bending_strength"),
        ("return {'bending_strength': float('nan')}", "bending_strength is nan, not"),
        ("return {'bending_strength': None}", "bending_strength is None, not a fin"),
        ("return {'bending_strength': curve['stress']}", "results failed: KeyError"),
    ],
)
def test_results_that_arent_the_ones_named_are_an_error(
    tmp_path: Path, body: str, message: str
) -> None:
    """The message names the script, since the script is what's wrong."""
    source = f"def results(curve, settings, specimen):\n    {body}\n"
    kind = read_kind(write_bending(tmp_path, results=source), "a-test")
    with pytest.raises(ScriptError, match=f"^a-test/results.py: {message}"):
        kind.results({"force": [1.0]}, {}, BOX)


@pytest.mark.req("APP-9")
def test_a_curve_that_gives_no_result_is_told_in_the_scripts_words(
    tmp_path: Path,
) -> None:
    """A `ValueError` says what's wrong with the curve, not with the script."""
    source = "def results(*_):\n    raise ValueError('it never broke')\n"
    kind = read_kind(write_bending(tmp_path, results=source), "a-test")
    with pytest.raises(ValueError, match=r"^it never broke$"):
        kind.results({}, {}, BOX)


@pytest.mark.req("APP-9", "EXP-1")
def test_problems_are_the_scripts_or_none_without_the_function(tmp_path: Path) -> None:
    """The function can be left out if there's nothing to check."""
    assert read_kind(write_bending(tmp_path / "a"), "a-test").problems({}) == []
    clash = "def problems(settings):\n    return ['too short'] * settings['span']\n"
    kind = read_kind(write_bending(tmp_path / "b", results=RESULTS + clash), "a-test")
    assert kind.problems({"span": 2}) == ["too short", "too short"]
    text = "def problems(settings):\n    return 'too short'\n"
    kind = read_kind(write_bending(tmp_path / "c", results=RESULTS + text), "a-test")
    with pytest.raises(ScriptError, match="'too short', not a list of sentences"):
        kind.problems({})


@pytest.mark.req("APP-9", "EXP-1")
def test_problems_that_fails_is_told_as_the_scripts_fault(tmp_path: Path) -> None:
    """Even with a `ValueError`, which `results` would raise about a curve."""
    source = "import math\ndef problems(settings):\n    return [math.sqrt(-1)]\n"
    kind = read_kind(write_bending(tmp_path, results=RESULTS + source), "a-test")
    with pytest.raises(ScriptError, match=r"^a-test/results.py: problems failed: Val"):
        kind.problems({})


@pytest.mark.req("APP-9", "EXP-6")
def test_two_readings_of_a_plugin_are_equal_until_it_says_something_else(
    tmp_path: Path,
) -> None:
    """So two plans of the same study are."""
    folder = write_bending(tmp_path)
    first = read_kind(folder, "a-test")
    assert read_kind(folder, "a-test") == first
    about = folder / "test.toml"
    about.write_text(about.read_text().replace("Three-point bending", "Bending"))
    assert read_kind(folder, "a-test") != first


@pytest.mark.req("APP-9")
def test_reading_and_running_a_plugin_writes_nothing_beside_it(tmp_path: Path) -> None:
    """No `__pycache__`, in a folder that may be the user's or read-only."""
    folder = write_bending(tmp_path)
    read_kind(folder, "a-test").results({"force": [1.0]}, {"span": 0.1}, BOX)
    assert {p.name for p in folder.iterdir()} == {
        "test.toml",
        "loading.py",
        "results.py",
    }
