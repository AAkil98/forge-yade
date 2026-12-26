# SPDX-License-Identifier: MIT
"""Building a paper's exhibits, with what they were built from (REPRO-8).

`build_exhibits` runs the paper's `exhibits.py` and writes what it builds
into `papers/<paper>/exhibits/`, which is kept in git (PAPER-6). Only
committed code builds exhibits (REPRO-9). The record is written last, and
holds no time, so a build that changes nothing writes the same bytes.

The folder is forge's: a file there that no build wrote stops the build,
rather than being deleted. Hidden files, which file browsers write, don't.
"""

from __future__ import annotations

import hashlib
import os
import runpy
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from forge_yade.exhibits.builders import Cited, ExhibitError, Exhibits
from forge_yade.provenance.fingerprint import exhibits_fingerprint
from forge_yade.provenance.records import code
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.paper import (
    EXHIBITS,
    FORMAT,
    PROVENANCE_FILE,
    VALUES_FILE,
    ExhibitsProvenance,
    PaperConfig,
    read,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

SCRIPT = "exhibits.py"
"""A paper's code that builds its exhibits, in `papers/<paper>/` (PAPER-1)."""

STYLES = Path(__file__).with_name("styles")
"""The journals' style files: `<journal>.mplstyle` (PAPER-3)."""

TEMPORARY = ".tmp-"
"""What follows the name of a hidden file that's still being written."""

HEADER = "% Written by forge from results: changes made here are lost.\n"
"""The first line of `values.tex`."""


@dataclass(frozen=True)
class Paper:
    """A paper whose exhibits are to be built."""

    name: str
    """Its name: its folder in `papers/`."""

    folder: Path
    """That folder."""

    config: PaperConfig
    """Its `paper.toml`."""


def build_exhibits(
    paper: Paper, store: Path, cited: Mapping[str, Cited], environment: str, repo: Path
) -> ExhibitsProvenance:
    """Build a paper's exhibits, write them, and return their record.

    `store` is a folder already checked to be a data store, `cited` the
    studies the paper cites, by name, `environment` the image building them,
    and `repo` the checkout with the paper.
    """
    checkout = code(repo)
    if checkout.uncommitted:
        message = (
            f"{paper.name}: the repo has uncommitted changes, and exhibits are"
            " built only from committed code (REPRO-9)"
        )
        raise ExhibitError(message)
    journal = _style(paper.config.journal)
    exhibits = Exhibits(
        store, {study: cited[study] for study in paper.config.studies}, journal
    )
    script = paper.folder / SCRIPT
    _run(script, exhibits)
    files = dict(exhibits.files)
    if exhibits.macros:
        files[VALUES_FILE] = (HEADER + "\n".join(exhibits.macros) + "\n").encode()
    record = ExhibitsProvenance(
        format=FORMAT,
        paper=paper.name,
        commit=checkout.commit,
        fingerprint=exhibits_fingerprint(
            script,
            paper.config.journal,
            {study.kind.name: study.kind for study in cited.values()}.values(),
        ),
        environment=environment,
        files={
            name: hashlib.sha256(data).hexdigest()
            for name, data in sorted(files.items())
        },
        exhibits=exhibits.built,
    )
    _write(paper.folder / EXHIBITS, record, files)
    return record


def _style(journal: str) -> Path:
    """Return a journal's style file."""
    path = STYLES / f"{journal}.mplstyle"
    if not path.is_file():
        known = ", ".join(sorted(p.stem for p in STYLES.glob("*.mplstyle")))
        message = f"no style for the journal {journal!r}, only for {known} (PAPER-3)"
        raise ExhibitError(message)
    return path


def _run(script: Path, exhibits: Exhibits) -> None:
    """Run a paper's `exhibits.py`: its `build` makes each exhibit."""
    shown = f"{script.parent.name}/{SCRIPT}"
    if not script.is_file():
        message = f"{shown} doesn't exist, and it says which exhibits to build"
        raise ExhibitError(message)
    build = runpy.run_path(str(script)).get("build")
    if not callable(build):
        message = f"{shown} defines no build(exhibits)"
        raise ExhibitError(message)
    build(exhibits)
    if not exhibits.built:
        message = f"{shown} builds no exhibit"
        raise ExhibitError(message)


def _write(folder: Path, record: ExhibitsProvenance, files: dict[str, bytes]) -> None:
    """Write the exhibits, remove those no longer built, then write the record."""
    folder.mkdir(exist_ok=True)
    path = folder / PROVENANCE_FILE
    before: set[str] = set()
    if path.exists():
        try:
            before = set(read(path).files)
        except FormatError as error:
            raise ExhibitError(str(error)) from error
    for left in folder.glob(f".*{TEMPORARY}*"):
        left.unlink()  # by a build that was interrupted
    there = {found.name for found in folder.iterdir() if found.name[0] != "."}
    unknown = sorted(there - before - set(files) - {PROVENANCE_FILE})
    if unknown:
        message = (
            f"{folder} holds files no build wrote: {', '.join(unknown)}. Only"
            " exhibits belong there: move them elsewhere"
        )
        raise ExhibitError(message)
    for name, data in files.items():
        _replace(folder / name, data)
    for name in before - set(files):
        (folder / name).unlink(missing_ok=True)
    _replace(path, (record.model_dump_json(indent=2) + "\n").encode())


def _replace(path: Path, data: bytes) -> None:
    """Write a file whole or not at all, in place of the one that's there."""
    with tempfile.NamedTemporaryFile(
        dir=path.parent, prefix=f".{path.name}{TEMPORARY}", delete=False
    ) as file:
        temporary = Path(file.name)
        try:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            temporary.unlink()
            raise
    temporary.chmod(0o644)
    temporary.replace(path)
