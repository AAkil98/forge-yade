# SPDX-License-Identifier: MIT
"""Checks of the simulation code's text, and of its tests.

The code is src/forge_yade/sim/, and each test plugin's loading.py.

Like the other rules of this folder, each finds nothing in the repo, and finds
the fault in a made-up case.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SIM = REPO / "src" / "forge_yade" / "sim"
TESTS = REPO / "catalog" / "tests"
SIMULATION_TESTS = REPO / "tests" / "simulation"


def imports(tree: ast.AST) -> set[str]:
    """Return every module a file imports, and every name it imports from one."""
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


# What a run holds depends on its inputs alone, for REPRO-4.

CLOCKS = {"time", "datetime", "yade.timing"}
"""The modules that read the clock."""

HIDDEN_STATE = {
    "memoizeDb",  # YADE's cache of packings, off unless it's given
    "realPeriod",  # an engine's period in real time
    "realtime",  # the scene's age in real time
}
"""The names in YADE's interface that bring in the clock or an earlier run."""


def hidden_state(source: str) -> list[str]:
    """Return what makes simulation code depend on more than its inputs."""
    tree = ast.parse(source)
    named = {
        name
        for node in ast.walk(tree)
        for name in (getattr(node, "attr", None), getattr(node, "arg", None))
        if isinstance(name, str)
    }
    return sorted((imports(tree) & CLOCKS) | (named & HIDDEN_STATE))


@pytest.mark.req("REPRO-4")
def test_the_simulation_depends_on_its_inputs_alone() -> None:
    """Not on the clock, nor on packings that YADE kept from earlier runs."""
    files = [*SIM.rglob("*.py"), *TESTS.glob("*/loading.py")]
    assert {path.name for path in files} >= {"run.py", "loading.py"}
    found = {
        str(path.relative_to(REPO)): hidden_state(path.read_text()) for path in files
    }
    assert {name: what for name, what in found.items() if what} == {}


@pytest.mark.req("REPRO-4")
@pytest.mark.parametrize(
    ("source", "found"),
    [
        ("import time", ["time"]),
        ("from datetime import datetime", ["datetime"]),
        ("from yade import timing", ["yade.timing"]),
        ("PyRunner(command='f()', realPeriod=2)", ["realPeriod"]),
        ("runner.realPeriod = 2", ["realPeriod"]),
        ("started = omega.realtime", ["realtime"]),
        ("pack.randomDensePack(shape, memoizeDb='/tmp/x')", ["memoizeDb"]),
        ("omega.time  # the simulated time\nPyRunner(iterPeriod=2)", []),
    ],
)
def test_hidden_state_is_found(source: str, found: list[str]) -> None:
    """Whether it's imported, set or passed; simulated time is fine."""
    assert hidden_state(source) == found


# Every contact model, kind of test and recorder has a simulation test, for QUAL-2.


def parts(sim: Path, plugins: Path) -> set[str]:
    """Return each contact model and recorder as it's imported, and kind of test."""
    modules = {
        f"forge_yade.sim.contact_models.{path.stem}"
        for path in (sim / "contact_models").glob("*.py")
        if path.stem != "__init__"
    }
    modules |= {path.parent.name for path in plugins.glob("*/loading.py")}
    recorders = ast.parse((sim / "recorders.py").read_text(encoding="utf-8"))
    return modules | {
        f"forge_yade.sim.recorders.{node.name}"
        for node in recorders.body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    }


def texts(tree: ast.AST) -> set[str]:
    """Return every string a file holds, among them the kinds of test it names."""
    return {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }


def untested(sim: Path, plugins: Path, tests: Path) -> set[str]:
    """Return the parts that no simulation test file for QUAL-2 imports or names."""
    used: set[str] = set()
    for path in tests.glob("test_*.py"):
        source = path.read_text(encoding="utf-8")
        if '"QUAL-2"' in source:
            tree = ast.parse(source)
            used |= imports(tree) | texts(tree)
    return parts(sim, plugins) - used


@pytest.mark.req("QUAL-2")
def test_every_part_of_the_simulation_has_a_simulation_test() -> None:
    """Every contact model, kind of test and recorder."""
    assert parts(SIM, TESTS) >= {
        "forge_yade.sim.contact_models.cpm",
        "uniaxial-compression",
        "forge_yade.sim.recorders.series",
    }
    assert untested(SIM, TESTS, SIMULATION_TESTS) == set()


@pytest.mark.req("QUAL-2")
def test_a_part_without_a_simulation_test_is_found(tmp_path: Path) -> None:
    """One of each kind, and a test that doesn't count since it cites nothing."""
    sim, plugins, tests = (tmp_path / name for name in ("sim", "plugins", "tests"))
    for path in (
        *(sim / "contact_models/a.py", sim / "contact_models/b.py"),
        *(plugins / "bending/loading.py", plugins / "shear/loading.py"),
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    (sim / "recorders.py").write_text("def d(): ...\ndef _e(): ...\n")
    tests.mkdir()
    (tests / "test_a.py").write_text(
        'import forge_yade.sim.contact_models.a\nCITED = "QUAL-2"\nKIND = "shear"\n',
        encoding="utf-8",
    )
    (tests / "test_b.py").write_text("import forge_yade.sim.contact_models.b\n")
    assert untested(sim, plugins, tests) == {
        "forge_yade.sim.contact_models.b",
        "bending",
        "forge_yade.sim.recorders.d",
    }
