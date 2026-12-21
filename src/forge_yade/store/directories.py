# SPDX-License-Identifier: MIT
"""The states of run and packing directories, read from the directories alone.

The contract is docs/interfaces/run-directory.md §2. Reading writes
nothing, so it can't tell a running run from an interrupted one: that takes
touching a file in the claim (§3). Both are `started` here.

A complete directory never changes (DATA-3). One whose outputs don't match
the checksums in its `provenance.json`, or whose records can't be read, is
damaged: a person has to look at it, so reading it raises
`DirectoryError`.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Literal

from forge_yade.schemas.base import FormatError, read_versioned
from forge_yade.schemas.run_directory import (
    FAILURE_FILE,
    PROVENANCE_FILE,
    READS,
    Failure,
    PackingProvenance,
    RunProvenance,
)

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

PACKINGS = "packings"
"""The store's folder of packing directories (§7.2)."""

RUNS = "runs"
"""The store's folder of run directories (§7.2)."""

RESULTS = "results"
"""The store's folder of results: `results/<study>/<results-id>/` (decision 0013)."""

State = Literal["absent", "started", "failed", "complete"]
"""What a directory holds, as far as reading it can tell (run-directory.md §2)."""

_CHUNK = 1 << 20


class DirectoryError(Exception):
    """A run or packing directory that breaks its contract; the message names it."""


def checksum(path: Path) -> str:
    """Return the SHA-256 of a file's bytes, in lowercase hex (DATA-6)."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        while chunk := file.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def run_state(store: Path, run_id: str) -> State:
    """Return the state of the run directory `runs/<run_id>/` of a store."""
    return _state(store / RUNS / run_id, RunProvenance)


def packing_state(store: Path, packing_id: str) -> State:
    """Return the state of the packing directory `packings/<packing_id>/`."""
    return _state(store / PACKINGS / packing_id, PackingProvenance)


def run_record(store: Path, run_id: str) -> RunProvenance:
    """Return the provenance record of a complete run (run-directory.md §2).

    A run that isn't complete raises `DirectoryError`, as does a damaged one.
    """
    directory = store / RUNS / run_id
    if not (directory / PROVENANCE_FILE).is_file():
        message = f"{_shown(directory)} isn't complete: it has no {PROVENANCE_FILE}"
        raise DirectoryError(message)
    return _record(directory, RunProvenance)


def complete_runs(store: Path) -> Iterator[RunProvenance]:
    """Yield the provenance record of every complete run in a store.

    Their outputs aren't checked against their checksums: `run_state` does
    that for the runs a command uses.
    """
    for directory in _directories(store / RUNS):
        yield _record(directory, RunProvenance)


def complete_packings(store: Path) -> Iterator[PackingProvenance]:
    """Yield the provenance record of every complete packing in a store."""
    for directory in _directories(store / PACKINGS):
        yield _record(directory, PackingProvenance)


def _directories(folder: Path) -> Iterator[Path]:
    """Yield the complete directories of a store's folder, by name."""
    if not folder.is_dir():
        return
    for directory in sorted(folder.iterdir()):
        if directory.is_dir() and (directory / PROVENANCE_FILE).is_file():
            yield directory


def _state(directory: Path, schema: type[RunProvenance | PackingProvenance]) -> State:
    if (directory / PROVENANCE_FILE).is_file():
        record = _record(directory, schema)
        for name, expected in sorted(record.outputs.items()):
            path = directory / name
            if not path.is_file():
                problem = f"{name} is missing, and {PROVENANCE_FILE} lists it"
            elif checksum(path) != expected:
                problem = (
                    f"{name} doesn't match its checksum in {PROVENANCE_FILE},"
                    " so it changed after the directory was complete"
                )
            else:
                continue
            message = f"{_shown(directory)}: {problem} (DATA-3)"
            raise DirectoryError(message)
        return "complete"
    if (directory / FAILURE_FILE).is_file():
        _read(directory / FAILURE_FILE, Failure)
        return "failed"
    if directory.is_dir():
        return "started"
    return "absent"


def _record[T: RunProvenance | PackingProvenance](
    directory: Path, schema: type[T]
) -> T:
    """Read a complete directory's provenance record, and check its name is its ID."""
    record = _read(directory / PROVENANCE_FILE, schema)
    found = record.run_id if isinstance(record, RunProvenance) else record.packing_id
    if found != directory.name:
        message = f"{_shown(directory)}: {PROVENANCE_FILE} is that of {found}"
        raise DirectoryError(message)
    return record


def _read[T: RunProvenance | PackingProvenance | Failure](
    path: Path, schema: type[T]
) -> T:
    """Read a record, naming it in messages from the store, not the container."""
    shown = f"{_shown(path.parent)}/{path.name}"
    try:
        return read_versioned(path, schema, READS, shown)
    except FormatError as error:
        raise DirectoryError(str(error)) from error


def _shown(directory: Path) -> str:
    """Name a directory as the store's layout does, such as `runs/<run-id>`."""
    return f"{directory.parent.name}/{directory.name}"
