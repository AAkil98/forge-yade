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

- A run's fingerprint leaves out the contact models and protocols it
  doesn't use, and the schemas only they import, so adding a protocol
  changes no other run's ID (EXP-6).
- A packing's leaves out every contact model and protocol, since packing
  generation uses none (CONCEPT-2, ARCH-4).

Any other file in `sim/` counts, whether or not the code imports it, so no
change that could reach a result goes unseen. Imports count wherever they
are written, those only type checkers read included, and they're read from
the source, not run. The simulation code imports only `sim/` and
`schemas/` (ARCH-9): an import of any other part of the package is refused,
since its code would reach results unseen. Changing how fingerprints are
computed changes every run ID, so it needs a decision record (ARCH-11).

The analysis code's fingerprint covers `analysis/` and the results schema,
so a change to how metrics are computed or written gives results a new ID
(decision 0013).

The exhibit code's covers what the analysis code's does, `exhibits/` with
the paper's own journal style and no other, and the paper's `exhibits.py`,
so `forge paper check` finds exhibits that older code built (PAPER-8).
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
"""The package whose code runs inside YADE: `src/forge_yade/`."""

SIM = "sim"
"""The package's folder of simulation code (EXP-6)."""

SCHEMAS = "schemas"
"""The package's folder of formats, whose imported modules count (decision 0014)."""

CONTACT_MODELS = "sim/contact_models"
"""The folder with a module per contact model (ARCH-4)."""

PROTOCOLS = "sim/protocols"
"""The folder with a module per test protocol."""

ANALYSIS = "analysis"
"""The package's folder of analysis code: metrics and results (decision 0013)."""

EXHIBITS = "exhibits"
"""The package's folder of exhibit builders (PAPER-1)."""

STYLES = "exhibits/styles"
"""The folder with a style file per journal (PAPER-3)."""

RESULTS_SCHEMA = "schemas/results.py"
"""The schema of results, which the analysis code's fingerprint covers."""


def run_fingerprint(contact_model: str, loading: str, package: Path = PACKAGE) -> str:
    """Return the fingerprint of a run's simulation code (EXP-6).

    `contact_model` is the material's, such as `cpm`, and `loading` the
    protocol's, such as `uniaxial-compression`. Their modules count, and
    the other contact models and protocols don't.
    """
    return _hash(package, run_files(contact_model, loading, package))


def packing_fingerprint(package: Path = PACKAGE) -> str:
    """Return the fingerprint of the packing code: no contact model or protocol."""
    return _hash(package, packing_files(package))


def run_files(contact_model: str, loading: str, package: Path = PACKAGE) -> list[str]:
    """Return the files a run's fingerprint covers: paths in the package, sorted."""
    used: dict[str, str | None] = {
        CONTACT_MODELS: _module(package, CONTACT_MODELS, contact_model),
        PROTOCOLS: _module(package, PROTOCOLS, loading),
    }
    return _files(package, used)


def packing_files(package: Path = PACKAGE) -> list[str]:
    """Return the files a packing's fingerprint covers, as `run_files` does."""
    return _files(package, {CONTACT_MODELS: None, PROTOCOLS: None})


def analysis_fingerprint(package: Path = PACKAGE) -> str:
    """Return the fingerprint of the analysis code, which results record (DATA-7)."""
    return _hash(package, analysis_files(package))


def analysis_files(package: Path = PACKAGE) -> list[str]:
    """Return the files the analysis code's fingerprint covers, sorted."""
    return sorted([*_folder(package, ANALYSIS), RESULTS_SCHEMA])


def exhibits_fingerprint(script: Path, journal: str, package: Path = PACKAGE) -> str:
    """Return the fingerprint of the code that builds a paper's exhibits (PAPER-8).

    `script` is the paper's `exhibits.py`, and `journal` names its style. The
    script counts by its contents, under its file name, wherever the paper is.
    """
    checksums = _checksums(package, exhibits_files(journal, package))
    checksums[script.name] = hashlib.sha256(script.read_bytes()).hexdigest()
    return _digest(checksums)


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
    """Return the module's name in `folder` for a contact model or loading type."""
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
    return {
        name: hashlib.sha256((package / name).read_bytes()).hexdigest()
        for name in files
    }


def _digest(checksums: dict[str, str]) -> str:
    """Return the SHA-256 of checksums by path, as canonical JSON."""
    text = json.dumps(
        checksums, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    return hashlib.sha256(text.encode()).hexdigest()


def _files(package: Path, used: dict[str, str | None]) -> list[str]:
    """Return the simulation code's files, less the plugins unused, and its schemas.

    `used` gives, for each folder of plugins, the module that counts, or
    None for none. Each folder's `__init__.py` always counts.
    """
    files = {name for name in _folder(package, SIM) if not _unused(name, used)}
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


def _unused(name: str, used: dict[str, str | None]) -> bool:
    """Whether the file is part of a contact model or protocol that doesn't count."""
    for folder, module in used.items():
        if not name.startswith(f"{folder}/"):
            continue
        plugin = name.removeprefix(f"{folder}/").split("/")[0].removesuffix(".py")
        return plugin not in {"__init__", module}
    return False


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
