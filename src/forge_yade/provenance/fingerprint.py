# SPDX-License-Identifier: MIT
"""Fingerprints of the simulation code (EXP-6, EXP-8).

A fingerprint is the SHA-256 of a list of files: each file's path in the
package, such as `sim/run.py`, with the SHA-256 of its bytes, written as
canonical JSON (DATA-6). The files are those in `sim/` and `schemas/`,
leaving out `__pycache__` folders and hidden files, which Python and file
browsers write. Other files of the package aren't simulation code, so
changing them re-runs nothing (EXP-7).

- A run's fingerprint leaves out the contact models and protocols it
  doesn't use, so adding a protocol changes no other run's ID (EXP-6).
- A packing's leaves out every contact model and protocol, since packing
  generation uses none (CONCEPT-2, ARCH-4).

Any other file in `sim/` or `schemas/` counts, whether or not the code
imports it, so no change that could reach a result goes unseen. Changing
how fingerprints are computed changes every run ID, so it needs a decision
record (ARCH-11).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
"""The package whose code runs inside YADE: `src/forge_yade/`."""

FOLDERS = ("sim", "schemas")
"""The package's folders that hold simulation code (EXP-6)."""

CONTACT_MODELS = "sim/contact_models"
"""The folder with a module per contact model (ARCH-4)."""

PROTOCOLS = "sim/protocols"
"""The folder with a module per test protocol."""


def run_fingerprint(contact_model: str, loading: str, package: Path = PACKAGE) -> str:
    """Return the fingerprint of a run's simulation code (EXP-6).

    `contact_model` is the material's, such as `cpm`, and `loading` the
    protocol's, such as `uniaxial-compression`. Their modules count, and
    the other contact models and protocols don't.
    """
    used: dict[str, str | None] = {
        CONTACT_MODELS: _module(package, CONTACT_MODELS, contact_model),
        PROTOCOLS: _module(package, PROTOCOLS, loading),
    }
    return _fingerprint(package, used)


def packing_fingerprint(package: Path = PACKAGE) -> str:
    """Return the fingerprint of the packing code: no contact model or protocol."""
    return _fingerprint(package, {CONTACT_MODELS: None, PROTOCOLS: None})


def _module(package: Path, folder: str, name: str) -> str:
    """Return the module's name in `folder` for a contact model or loading type."""
    module = name.replace("-", "_")
    if not (package / folder / f"{module}.py").is_file():
        message = f"{folder}/ has no module for {name!r}: {module}.py"
        raise LookupError(message)
    return module


def _fingerprint(package: Path, used: dict[str, str | None]) -> str:
    """Return the SHA-256 of the simulation code's files, less the plugins unused.

    `used` gives, for each folder of plugins, the module that counts, or
    None for none. Each folder's `__init__.py` always counts.
    """
    files = {}
    for folder in FOLDERS:
        for path in sorted((package / folder).rglob("*")):
            relative = path.relative_to(package)
            if not path.is_file() or any(
                part.startswith(".") or part == "__pycache__" for part in relative.parts
            ):
                continue
            name = relative.as_posix()
            if _unused(name, used):
                continue
            files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    text = json.dumps(files, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def _unused(name: str, used: dict[str, str | None]) -> bool:
    """Whether the file is part of a contact model or protocol that doesn't count."""
    for folder, module in used.items():
        if not name.startswith(f"{folder}/"):
            continue
        plugin = name.removeprefix(f"{folder}/").split("/")[0].removesuffix(".py")
        return plugin not in {"__init__", module}
    return False
