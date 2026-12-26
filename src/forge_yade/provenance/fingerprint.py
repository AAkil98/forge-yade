# SPDX-License-Identifier: MIT
"""Fingerprints of the code behind runs, results and exhibits (EXP-6, PAPER-8).

A fingerprint is the SHA-256 of a list of files: each file's path in the
package, such as `sim/run.py`, with the SHA-256 of its bytes, written as
canonical JSON (DATA-6). The files are:

- those in `sim/`, leaving out `__pycache__` folders and hidden files,
  which Python and file browsers write;
- the modules of `schemas/` that those files import, directly or through
  each other, with `schemas/__init__.py`, which every such import runs.

Other files of the package aren't simulation code, so changing them, or
adding a schema the simulation code doesn't import, re-runs nothing (EXP-7).

- A run's fingerprint leaves out the contact models it doesn't use, and the
  schemas only they import, so adding one changes no other run's ID (EXP-6).
- It covers the `loading.py` of its kind of test, and the names of what that
  records, in order, since `series.csv` follows it (decision 0031). They're
  listed as `test/loading.py` and `test/measures`, so a plugin counts the
  same wherever its folder is.
- A packing's leaves out every contact model and kind of test, since packing
  generation uses none (CONCEPT-2, ARCH-4).

Any other file in `sim/` counts, whether or not the code imports it, so no
change that could reach a result goes unseen. Imports count wherever they
are written, those only type checkers read included, and they're read from
the source, not run. The simulation code imports only `sim/` and
`schemas/` (ARCH-9): an import of any other part of the package is refused,
since its code would reach results unseen. Changing how fingerprints are
computed changes every run ID, so it needs a decision record (ARCH-11).

The analysis code's fingerprint covers `analysis/`, the results schema, and
the test's `results.py` with the names of its results, so a change to how
results are computed or written gives them a new ID (decision 0013).

The exhibit code's covers `analysis/` and the results schema, `exhibits/`
with the paper's own journal style and no other, the paper's `exhibits.py`,
and the `test.toml` and `results.py` of each kind of test it shows, so
`forge paper check` finds exhibits that older code built (PAPER-8).
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

from forge_yade.schemas.plugins import LOADING_FILE, RESULTS_FILE, TEST_FILE

if TYPE_CHECKING:
    from collections.abc import Iterable

    from forge_yade.schemas.plugins import KindOfTest

PACKAGE = Path(__file__).resolve().parents[1]
"""The package whose code runs inside YADE: `src/forge_yade/`."""

SIM = "sim"
"""The package's folder of simulation code (EXP-6)."""

SCHEMAS = "schemas"
"""The package's folder of formats, whose imported modules count (decision 0014)."""

CONTACT_MODELS = "sim/contact_models"
"""The folder with a module per contact model (ARCH-4)."""

ANALYSIS = "analysis"
"""The package's folder of analysis code: metrics and results (decision 0013)."""

EXHIBITS = "exhibits"
"""The package's folder of exhibit builders (PAPER-1)."""

STYLES = "exhibits/styles"
"""The folder with a style file per journal (PAPER-3)."""

RESULTS_SCHEMA = "schemas/results.py"
"""The schema of results, which the analysis code's fingerprint covers."""


def run_fingerprint(
    contact_model: str, kind: KindOfTest, package: Path = PACKAGE
) -> str:
    """Return the fingerprint of a run's simulation code (EXP-6).

    `contact_model` is the material's, such as `cpm`: its module counts, and
    the others don't. `kind` is the protocol's kind of test.
    """
    checksums = _checksums(package, run_files(contact_model, package))
    checksums[f"test/{LOADING_FILE}"] = _file(kind.folder / LOADING_FILE)
    checksums["test/measures"] = _names(kind.about.measures)
    return _digest(checksums)


def packing_fingerprint(package: Path = PACKAGE) -> str:
    """Return the fingerprint of the packing code: no contact model or test."""
    return _hash(package, packing_files(package))


def run_files(contact_model: str, package: Path = PACKAGE) -> list[str]:
    """Return the package's files that a run's fingerprint covers, sorted."""
    return _files(package, _module(package, CONTACT_MODELS, contact_model))


def packing_files(package: Path = PACKAGE) -> list[str]:
    """Return the files a packing's fingerprint covers, as `run_files` does."""
    return _files(package, None)


def analysis_fingerprint(kind: KindOfTest, package: Path = PACKAGE) -> str:
    """Return the fingerprint of the analysis code, which results record (DATA-7).

    `kind` is the study's kind of test, whose `results.py` computes them.
    """
    checksums = _checksums(package, analysis_files(package))
    checksums[f"test/{RESULTS_FILE}"] = _file(kind.folder / RESULTS_FILE)
    checksums["test/results"] = _names(kind.about.results)
    return _digest(checksums)


def analysis_files(package: Path = PACKAGE) -> list[str]:
    """Return the package's files that the analysis fingerprint covers, sorted."""
    return sorted([*_folder(package, ANALYSIS), RESULTS_SCHEMA])


def exhibits_fingerprint(
    script: Path, journal: str, kinds: Iterable[KindOfTest], package: Path = PACKAGE
) -> str:
    """Return the fingerprint of the code that builds a paper's exhibits (PAPER-8).

    `script` is the paper's `exhibits.py`, `journal` names its style, and
    `kinds` are the kinds of test of its studies. The script counts by its
    contents, under its file name, wherever the paper is.
    """
    checksums = _checksums(package, exhibits_files(journal, package))
    checksums[script.name] = _file(script)
    for kind in kinds:
        for path in shown_files(kind):
            checksums[f"tests/{kind.name}/{path.name}"] = _file(path)
    return _digest(checksums)


def shown_files(kind: KindOfTest) -> list[Path]:
    """Return a plugin's files that exhibits depend on, besides through its runs."""
    return [kind.folder / TEST_FILE, kind.folder / RESULTS_FILE]


def exhibits_files(journal: str, package: Path = PACKAGE) -> list[str]:
    """Return the package's files that an exhibit's fingerprint covers, sorted."""
    style = f"{STYLES}/{journal}.mplstyle"
    builders = [
        name
        for name in _folder(package, EXHIBITS)
        if name == style or not name.startswith(f"{STYLES}/")
    ]
    if style not in builders:
        message = f"{STYLES}/ has no style for the journal {journal!r}"
        raise LookupError(message)
    return sorted([*analysis_files(package), *builders])


def _module(package: Path, folder: str, name: str) -> str:
    """Return the module's name in `folder` for a contact model."""
    module = name.replace("-", "_")
    if not (package / folder / f"{module}.py").is_file():
        message = f"{folder}/ has no module for {name!r}: {module}.py"
        raise LookupError(message)
    return module


def _hash(package: Path, files: list[str]) -> str:
    """Return the SHA-256 of each file's path and checksum, as canonical JSON."""
    return _digest(_checksums(package, files))


def _checksums(package: Path, files: list[str]) -> dict[str, str]:
    """Return each file's checksum, by its path in the package."""
    return {name: _file(package / name) for name in files}


def _file(path: Path) -> str:
    """Return a file's checksum."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _names(names: Iterable[str]) -> str:
    """Return the checksum of some names, in their order."""
    return hashlib.sha256(",".join(names).encode()).hexdigest()


def _digest(checksums: dict[str, str]) -> str:
    """Return the SHA-256 of checksums by path, as canonical JSON."""
    text = json.dumps(
        checksums, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(text.encode()).hexdigest()


def _files(package: Path, contact_model: str | None) -> list[str]:
    """Return the simulation code's files, and the schemas they import.

    Of the contact models, only the module `contact_model` counts, or none.
    Their folder's `__init__.py` always does.
    """
    files = {name for name in _folder(package, SIM) if not _unused(name, contact_model)}
    return sorted(files | _schemas(package, files))


def _folder(package: Path, folder: str) -> list[str]:
    """Return a folder's files, as paths in the package, sorted.

    `__pycache__` folders and hidden files, which Python and file browsers
    write, are left out.
    """
    files = []
    for path in sorted((package / folder).rglob("*")):
        relative = path.relative_to(package)
        if path.is_file() and not any(
            part.startswith(".") or part == "__pycache__" for part in relative.parts
        ):
            files.append(relative.as_posix())
    return files


def _unused(name: str, contact_model: str | None) -> bool:
    """Whether the file is part of a contact model that doesn't count."""
    folder = f"{CONTACT_MODELS}/"
    if not name.startswith(folder):
        return False
    module = name.removeprefix(folder).split("/")[0].removesuffix(".py")
    return module not in {"__init__", contact_model}


def _schemas(package: Path, files: set[str]) -> set[str]:
    """Return the schema files that `files` import, directly or through each other.

    An import of the package from outside `sim/` and `schemas/` is refused
    (ARCH-9).
    """
    found: set[str] = set()
    waiting = sorted(name for name in files if name.endswith(".py"))
    while waiting:
        name = waiting.pop()
        for module in _imported(package.name, name, (package / name).read_bytes()):
            parts = module.split(".")
            if parts[0] != package.name or parts[1:2] == [SIM]:
                continue
            if parts[1:2] != [SCHEMAS]:
                message = (
                    f"{name} imports {module}: the simulation code imports only"
                    f" {SIM}/ and {SCHEMAS}/ (ARCH-9)"
                )
                raise LookupError(message)
            for schema in _module_files(package, parts[1:]):
                if schema not in found:
                    found.add(schema)
                    waiting.append(schema)
    return found


def _imported(package: str, name: str, source: bytes) -> list[str]:
    """Return the modules a file's import statements may load, by dotted name.

    `name` is the file's path in the package. For `from a import b`, both
    `a` and `a.b` are given, since `b` may be a module; names that aren't
    modules match no file.
    """
    modules = []
    for node in ast.walk(ast.parse(source, filename=name)):
        if isinstance(node, ast.Import):
            modules += [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                folder = [package, *name.split("/")[:-1]]
                parent = folder[: len(folder) - node.level + 1]
                base = ".".join([*parent, base] if base else parent)
            modules += [base, *(f"{base}.{alias.name}" for alias in node.names)]
    return modules


def _module_files(package: Path, parts: list[str]) -> list[str]:
    """Return the files that importing a module runs: its packages' and its own."""
    paths = ["/".join(parts[:end]) for end in range(1, len(parts) + 1)]
    return [
        candidate
        for path in paths
        for candidate in (f"{path}/__init__.py", f"{path}.py")
        if (package / candidate).is_file()
    ]
