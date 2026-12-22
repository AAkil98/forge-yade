# SPDX-License-Identifier: MIT
"""Unit tests of the import rules: ARCH-9, ARCH-1 and ARCH-4 (decision 0015).

The rules are import-linter contracts in pyproject.toml. These tests run
them on the package, check that they say exactly what the spec's dependency
diagram says (§5.2), and check that they find a broken rule.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from importlinter.cli import lint_imports

REPO = Path(__file__).resolve().parents[2]
PACKAGE = REPO / "src" / "forge_yade"
CONFIG = REPO / "pyproject.toml"
SPEC = REPO / "docs" / "spec" / "project.md"

# Any component may import schemas/, which imports none (ARCH-9).
SCHEMAS = "schemas"


def diagram() -> dict[str, set[str]]:
    """Return the spec's dependency diagram: what each component may import."""
    text = SPEC.read_text(encoding="utf-8")
    start = text.index("Components depend on each other only along these arrows")
    block = re.search(r"```mermaid\n(.*?)```", text[start:], re.DOTALL)
    assert block is not None
    arrows: dict[str, set[str]] = {}
    for line in block[1].splitlines()[1:]:
        node = re.fullmatch(r"\s*(\w+)\[.*\]", line)
        if node:
            arrows.setdefault(node[1], set())
            continue
        source, targets = (part.strip() for part in line.split("-->"))
        arrows[source] = {target.strip() for target in targets.split("&")}
        for target in arrows[source]:
            arrows.setdefault(target, set())
    return arrows


def existing() -> set[str]:
    """Return the diagram's components that exist, and schemas/.

    A folder that holds only `__pycache__`, left behind by switching from a
    branch that adds a component, counts as existing, and the tests fail
    until it's deleted.
    """
    names = {*diagram(), SCHEMAS}
    return {
        name
        for name in names
        if (PACKAGE / name).is_dir() or (PACKAGE / f"{name}.py").is_file()
    }


def contracts() -> dict[str, dict[str, Any]]:
    """Return the import-linter contracts in pyproject.toml, by ID."""
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    found = config["tool"]["importlinter"]["contracts"]
    return {contract["id"]: contract for contract in found}


def modules(names: set[str]) -> list[str]:
    """Return components' module names, sorted."""
    return sorted(f"forge_yade.{name}" for name in names)


def lint(config: Path, cwd: Path) -> str:
    """Run import-linter on the package under `cwd`/src; return its output."""
    code = (
        "import sys;"
        f"sys.path.insert(0, {str(cwd / 'src')!r});"
        "from importlinter.cli import lint_imports;"
        f"sys.exit(lint_imports(config_filename={str(config)!r}, no_cache=True))"
    )
    ran = subprocess.run(  # noqa: S603 - runs this Python with fixed code
        [sys.executable, "-c", code],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=False,
    )
    return ran.stdout + ran.stderr


@pytest.mark.req("ARCH-9", "ARCH-1", "ARCH-4")
def test_the_package_keeps_every_contract() -> None:
    """No component imports what its arrows don't reach."""
    assert lint_imports(config_filename=str(CONFIG), no_cache=True) == 0


@pytest.mark.req("ARCH-9")
def test_the_contracts_are_the_diagrams_arrows() -> None:
    """Each component's contract forbids what the diagram doesn't allow, only that."""
    arrows = diagram()
    found = contracts()
    components = existing()
    for name in sorted(components):
        allowed = {name, SCHEMAS} | arrows.get(name, set())
        contract = found[name]
        assert contract["type"] == "forbidden"
        assert contract["source_modules"] == [f"forge_yade.{name}"]
        assert sorted(contract["forbidden_modules"]) == modules(components - allowed)
        assert contract["allow_indirect_imports"] is True


@pytest.mark.req("ARCH-1")
def test_only_sim_may_import_yade() -> None:
    """Every component but sim/ is forbidden YADE, even through another."""
    contract = contracts()["yade"]
    assert contract["source_modules"] == modules(existing() - {"sim"})
    assert contract["forbidden_modules"] == ["yade"]
    assert "allow_indirect_imports" not in contract


@pytest.mark.req("ARCH-9", "ARCH-1", "ARCH-4")
def test_a_broken_rule_is_found(tmp_path: Path) -> None:
    """On a copy of the package, with an import that breaks each kind of rule."""
    copy = tmp_path / "src" / "forge_yade"
    shutil.copytree(PACKAGE, copy, ignore=shutil.ignore_patterns("__pycache__"))
    breaks = {
        "store/__init__.py": "import forge_yade.orchestration",
        "schemas/__init__.py": "import forge_yade.store",
        "config/__init__.py": "import yade",
        "sim/protocols/__init__.py": "from forge_yade.sim.contact_models import cpm",
    }
    for path, line in breaks.items():
        with (copy / path).open("a", encoding="utf-8") as module:
            module.write(f"\n{line}\n")
    output = lint(CONFIG, tmp_path)
    names = {contract["name"]: key for key, contract in contracts().items()}
    broken = {
        names[match[1]] for match in re.finditer(r"^(.+) BROKEN$", output, re.MULTILINE)
    }
    assert broken == {"store", "schemas", "yade", "contact-models"}, output
