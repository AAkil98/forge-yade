# SPDX-License-Identifier: MIT
"""Checks of the app's code that need neither Qt nor VTK, which it alone has.

The app's own tests are in `app/tests/` (app/README.md).
"""

from __future__ import annotations

import ast
import importlib.util
import tomllib
from pathlib import Path

import pytest

from forge_yade.orchestration.claims import ABANDONED_AFTER
from forge_yade.schemas import plugins
from tests.repo.test_rules import text_of, unlocked

REPO = Path(__file__).resolve().parents[2]
APP = REPO / "app" / "forge_app"
CATALOG = REPO / "catalog"


def code() -> dict[str, ast.Module]:
    """Return the app's modules, by name."""
    found = {
        path.name: ast.parse(path.read_text(encoding="utf-8"))
        for path in sorted(APP.rglob("*.py"))
    }
    assert "window.py" in found
    return found


def imported(tree: ast.Module) -> set[str]:
    """Return the packages that a module imports, wherever it does."""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return {name.partition(".")[0] for name in names}


def texts(tree: ast.Module) -> set[str]:
    """Return a module's strings, without its documentation."""
    documentation = {
        id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)
    }
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in documentation
    }


def in_the_catalog() -> set[str]:
    """Return the names of what's in forge's catalog, and of what its tests measure."""
    names = {path.stem for path in CATALOG.glob("*/*.toml")}
    for path in CATALOG.glob("materials/*.toml"):
        names.add(tomllib.loads(path.read_text(encoding="utf-8"))["contact_model"])
    for path in CATALOG.glob("tests/*/test.toml"):
        test = tomllib.loads(path.read_text(encoding="utf-8"))
        names |= {path.parent.name, test["name"]}
        for kind in ("settings", "measures", "results"):
            names |= set(test[kind]) | {one["label"] for one in test[kind].values()}
    return names


@pytest.mark.req("APP-29")
def test_the_app_imports_none_of_forges_code() -> None:
    """Commands and files are all that pass between them."""
    using = {name for name, tree in code().items() if "forge_yade" in imported(tree)}
    assert using == set()


@pytest.mark.req("APP-29")
def test_an_import_of_forges_code_is_found() -> None:
    """In a function too."""
    tree = ast.parse("def f():\n    from forge_yade.schemas import ids\n")
    assert imported(tree) == {"forge_yade"}


@pytest.mark.req("APP-8")
def test_the_app_names_nothing_of_the_catalog() -> None:
    """No material, contact model or kind of test, nor what one measures."""
    names = in_the_catalog()
    assert {"cpm", "uniaxial-compression", "axial_strain", "Stiffness"} <= names
    found = {name: texts(tree) & names for name, tree in code().items()}
    assert {name: named for name, named in found.items() if named} == {}


@pytest.mark.req("EXP-2", "APP-30")
def test_the_app_converts_units_as_forge_does() -> None:
    """Until `forge list` gives each value's, the app has a copy of the table."""
    spec = importlib.util.spec_from_file_location("app_units", APP / "units.py")
    assert spec is not None
    assert spec.loader is not None
    units = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(units)
    assert plugins.UNITS == units.UNITS


@pytest.mark.req("EXP-10")
def test_the_app_waits_as_long_as_forge_for_a_claim() -> None:
    """Before it says that a simulation was interrupted (run-directory.md, §3)."""
    (found,) = (
        ast.literal_eval(node.value)
        for node in code()["runs.py"].body
        if isinstance(node, ast.Assign)
        and ast.unparse(node.targets[0]) == "ABANDONED_AFTER"
    )
    assert found == ABANDONED_AFTER


@pytest.mark.req("REPRO-2")
@pytest.mark.parametrize("lock", ["requirements.lock", "requirements-dev.lock"])
def test_every_package_of_the_app_is_pinned(lock: str) -> None:
    """By its version and its hashes."""
    assert unlocked(text_of(f"app/{lock}")) == []
