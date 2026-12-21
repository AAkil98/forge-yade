# SPDX-License-Identifier: MIT
"""Readers of a data store's outputs, which record what they read (PAPER-1).

Analysis and exhibits read runs only through these readers. Each file is
read once, checked against the checksum in its run's `provenance.json`,
and recorded with that checksum, so results and exhibits can say exactly
what they were made from (REPRO-8, decision 0013). A file that doesn't
match its checksum changed after its run was complete: reading it raises
`DirectoryError` (DATA-3).
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from forge_yade.store.directories import RUNS, DirectoryError, run_record

if TYPE_CHECKING:
    from pathlib import Path


class RunReader:
    """Reads complete runs' outputs from a store, recording each file read."""

    def __init__(self, store: Path) -> None:
        """Read from `store`, a folder already checked to be a data store."""
        self._store = store
        self._read: dict[str, dict[str, str]] = {}

    @property
    def read(self) -> dict[str, dict[str, str]]:
        """For each run read, by ID, the files read, with their checksums."""
        return {run_id: dict(files) for run_id, files in self._read.items()}

    def output(self, run_id: str, name: str) -> bytes:
        """Return the bytes of one of a complete run's outputs, such as `series.csv`."""
        record = run_record(self._store, run_id)
        shown = f"{RUNS}/{run_id}/{name}"
        expected = record.outputs.get(name)
        if expected is None:
            message = f"{shown}: the run has no such output"
            raise DirectoryError(message)
        try:
            data = (self._store / RUNS / run_id / name).read_bytes()
        except FileNotFoundError as error:
            message = f"{shown} is missing, and the run's record lists it (DATA-3)"
            raise DirectoryError(message) from error
        if hashlib.sha256(data).hexdigest() != expected:
            message = (
                f"{shown} doesn't match its checksum in the run's record, so it"
                " changed after the run was complete (DATA-3)"
            )
            raise DirectoryError(message)
        self._read.setdefault(run_id, {})[name] = expected
        return data
