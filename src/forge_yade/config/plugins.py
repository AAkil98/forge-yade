# SPDX-License-Identifier: MIT
"""Reading a test plugin: a folder with three files (APP-9, decision 0031).

The contract is `docs/interfaces/test-plugin.md`. forge's own plugins and any
other are read by the same code. Reading one runs neither of its scripts
(APP-36): what they import, and the functions they define, are checked from
their source.
"""

from __future__ import annotations

import ast
import math
import runpy
import sys
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from forge_yade.config.files import ConfigError, read
from forge_yade.schemas.plugins import (
    LOADING_FILE,
    RESULTS_FILE,
    TEST_FILE,
    KindOfTest,
    Plugin,
    ScriptError,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

TESTS = "catalog/tests"
"""The folder that holds a plugin's folder per kind of test (ARCH-5)."""

OWN = Path(__file__).resolve().parents[3] / TESTS
"""Where forge's own plugins are, whatever folder the studies are in."""

MAY_IMPORT = {
    LOADING_FILE: ("numpy", "yade", "forge_yade.sim.scene"),
    RESULTS_FILE: ("numpy",),
}
"""What each script may import besides Python's standard library (APP-37)."""

DEFINES = {LOADING_FILE: "load", RESULTS_FILE: "results"}
"""The function that each script must have."""

PROBLEMS = "problems"
"""The function that `results.py` may have, to check settings together."""


def read_kind(folder: Path, shown: str) -> KindOfTest:
    """Read a plugin's folder, without running its scripts.

    `shown` is the folder's name in messages.
    """
    missing = [
        f"{shown}/{name}: missing; a test plugin has three files"
        for name in (TEST_FILE, LOADING_FILE, RESULTS_FILE)
        if not (folder / name).is_file()
    ]
    if missing:
        raise ConfigError("\n".join(missing))
    about = read(folder / TEST_FILE, Plugin, f"{shown}/{TEST_FILE}")
    found = [
        f"{shown}/{name}: {problem}"
        for name in DEFINES
        for problem in _script_problems(folder / name)
    ]
    if found:
        raise ConfigError("\n".join(found))
    script = Script(folder / RESULTS_FILE, f"{shown}/{RESULTS_FILE}")
    return KindOfTest(
        name=folder.name,
        folder=folder,
        about=about,
        results=partial(_results, script, tuple(about.results)),
        problems=partial(_problems, script),
    )


def _script_problems(path: Path) -> list[str]:
    """Return what a script does that its contract doesn't allow, from its source."""
    try:
        tree = ast.parse(path.read_bytes(), filename=path.name)
    except (SyntaxError, ValueError) as error:
        return [f"not Python: {error}"]
    allowed = MAY_IMPORT[path.name]
    problems = [
        f"line {line}: imports {module}; besides Python's standard library, it"
        f" may import only {', '.join(allowed)}"
        for line, module in _imports(tree, allowed)
    ]
    functions = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    if DEFINES[path.name] not in functions:
        problems.append(f"it defines no function {DEFINES[path.name]}")
    return problems


def _imports(tree: ast.AST, allowed: Sequence[str]) -> Iterator[tuple[int, str]]:
    """Yield the line and the name of each import that isn't allowed.

    Those under `if TYPE_CHECKING:` are left out, since they never run.
    """
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, ast.If) and _names(node.test) == "TYPE_CHECKING":
            for branch in node.orelse:
                yield from _imports(ast.Module([branch], []), allowed)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if not _may(alias.name, allowed):
                    yield node.lineno, alias.name
        elif isinstance(node, ast.ImportFrom):
            base = "." * node.level + (node.module or "")
            for alias in node.names:
                if not (_may(base, allowed) or _may(f"{base}.{alias.name}", allowed)):
                    yield node.lineno, base
                    break
        else:
            yield from _imports(node, allowed)


def _names(node: ast.expr) -> str | None:
    """Return the name that an expression is, such as `typing.TYPE_CHECKING`'s last."""
    if isinstance(node, ast.Attribute):
        return node.attr
    return node.id if isinstance(node, ast.Name) else None


def _may(module: str, allowed: Sequence[str]) -> bool:
    """Whether a module is the standard library's, or in one that's allowed."""
    if module.partition(".")[0] in sys.stdlib_module_names:
        return True
    return any(module == name or module.startswith(f"{name}.") for name in allowed)


@dataclass(frozen=True)
class Script:
    """A plugin's `results.py`."""

    path: Path
    """The file."""

    shown: str
    """Its name in messages."""

    def call(self, function: str, *arguments: object) -> object:
        """Run the script, then one of its functions; None if it doesn't have it.

        A `ValueError` is the script's way to say what's wrong with what it was
        given, so it goes through as it is.
        """
        try:
            found = runpy.run_path(str(self.path)).get(function)
            return None if found is None else found(*arguments)
        except ValueError:
            raise
        except Exception as error:
            raise self.failed(function, error) from error

    def failed(self, function: str, error: Exception) -> ScriptError:
        """Return the error that says a function of the script failed, and how."""
        kind = type(error).__name__
        return ScriptError(f"{self.shown}: {function} failed: {kind}: {error}")


def _results(
    script: Script,
    names: tuple[str, ...],
    curve: Mapping[str, Sequence[float]],
    settings: Mapping[str, Any],
    specimen: Mapping[str, Any],
) -> dict[str, float]:
    """Run a plugin's `results`, and check that it returns the results it names."""
    found = script.call(DEFINES[RESULTS_FILE], curve, settings, specimen)
    if not isinstance(found, dict) or set(found) != set(names):
        given = ", ".join(map(str, found)) if isinstance(found, dict) else repr(found)
        message = f"{script.shown}: results returned {given}, not {', '.join(names)}"
        raise ScriptError(message)
    for name, value in found.items():
        if not isinstance(value, int | float) or not math.isfinite(value):
            message = f"{script.shown}: {name} is {value!r}, not a finite number"
            raise ScriptError(message)
    return {name: float(found[name]) for name in names}


def _problems(script: Script, settings: Mapping[str, Any]) -> list[str]:
    """Run a plugin's `problems`, if it has one."""
    try:
        found = script.call(PROBLEMS, settings)
    except ScriptError:
        raise
    except ValueError as error:
        # It returns what's wrong with the settings, so this is a fault of its own.
        raise script.failed(PROBLEMS, error) from error
    if found is None:
        return []
    if not isinstance(found, list) or not all(isinstance(p, str) for p in found):
        message = (
            f"{script.shown}: problems returned {found!r}, not a list of sentences"
        )
        raise ScriptError(message)
    return found
