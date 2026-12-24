# SPDX-License-Identifier: MIT
"""Checks of the simulation code's text, src/forge_yade/sim/, and of its tests.

Like the other rules of this folder, each finds nothing in the repo, and finds
the fault in a made-up case.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SIM = REPO / "src" / "forge_yade" / "sim"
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
    files = sorted(SIM.rglob("*.py"))
    assert files
    found = {
        str(path.relative_to(SIM)): hidden_state(path.read_text()) for path in files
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


# Every contact model, protocol and recorder has a simulation test, for QUAL-2.


def parts(sim: Path) -> set[str]:
    """Return each contact model, protocol and recorder, as it's imported."""
    modules = {
        f"forge_yade.sim.{folder}.{path.stem}"
        for folder in ("contact_models", "protocols")
        for path in (sim / folder).glob("*.py")
        if path.stem != "__init__"
    }
    recorders = ast.parse((sim / "recorders.py").read_text(encoding="utf-8"))
    return modules | {
        f"forge_yade.sim.recorders.{node.name}"
        for node in recorders.body
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_")
    }


def untested(sim: Path, tests: Path) -> set[str]:
    """Return the parts that no simulation test file for QUAL-2 imports."""
    used: set[str] = set()
    for path in tests.glob("test_*.py"):
        source = path.read_text(encoding="utf-8")
        if '"QUAL-2"' in source:
            used |= imports(ast.parse(source))
    return parts(sim) - used


@pytest.mark.req("QUAL-2")
def test_every_part_of_the_simulation_has_a_simulation_test() -> None:
    """Every contact model, protocol and recorder."""
    assert len(parts(SIM)) >= len(("cpm", "uniaxial_compression", "series"))
    assert untested(SIM, SIMULATION_TESTS) == set()


@pytest.mark.req("QUAL-2")
def test_a_part_without_a_simulation_test_is_found(tmp_path: Path) -> None:
    """One of each kind, and a test that doesn't count since it cites nothing."""
    sim, tests = tmp_path / "sim", tmp_path / "tests"
    for name in ("contact_models/a.py", "contact_models/b.py", "protocols/c.py"):
        (sim / name).parent.mkdir(parents=True, exist_ok=True)
        (sim / name).touch()
    (sim / "recorders.py").write_text("def d(): ...\ndef _e(): ...\n")
    tests.mkdir()
    (tests / "test_a.py").write_text(
        'import forge_yade.sim.contact_models.a\nCITED = "QUAL-2"\n', encoding="utf-8"
    )
    (tests / "test_b.py").write_text("import forge_yade.sim.contact_models.b\n")
    assert untested(sim, tests) == {
        "forge_yade.sim.contact_models.b",
        "forge_yade.sim.protocols.c",
        "forge_yade.sim.recorders.d",
    }
