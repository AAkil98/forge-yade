# SPDX-License-Identifier: MIT
"""Readers of a data store's outputs, which record what they read (PAPER-1).

Analysis and exhibits read runs and results only through these readers.
Each file is read once, checked against the checksum in its folder's
`provenance.json`, and recorded with that checksum, so results and exhibits
can say exactly what they were made from (REPRO-8, decision 0013). A file
that doesn't match its checksum changed after it was complete: reading it
raises `DirectoryError` (DATA-3).
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

from forge_yade.schemas import results
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.paper import ResultsRead
from forge_yade.store.directories import RESULTS, RUNS, DirectoryError, run_record

if TYPE_CHECKING:
    from pathlib import Path

    from forge_yade.schemas.results import ResultsProvenance
    from forge_yade.schemas.run_directory import RunProvenance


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

    def record(self, run_id: str) -> RunProvenance:
        """Return a complete run's record: its inputs, code and outputs.

        Reading it alone isn't recorded, since it holds no output.
        """
        return run_record(self._store, run_id)

    def output(self, run_id: str, name: str) -> bytes:
        """Return the bytes of one of a complete run's outputs, such as `series.csv`."""
        shown = f"{RUNS}/{run_id}/{name}"
        expected = self.record(run_id).outputs.get(name)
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


class ResultsReader:
    """Reads studies' results from a store, recording each file read."""

    def __init__(self, store: Path) -> None:
        """Read from `store`, a folder already checked to be a data store."""
        self._store = store
        self._read: dict[str, tuple[str, dict[str, str]]] = {}

    @property
    def read(self) -> dict[str, ResultsRead]:
        """For each results folder read, by ID, its study and the files read."""
        return {
            results_id: ResultsRead(study=study, files=dict(files))
            for results_id, (study, files) in self._read.items()
        }

    def record(self, study: str, results_id: str) -> ResultsProvenance:
        """Return a results folder's record: what it was computed from.

        Reading it alone isn't recorded, since it holds no result.
        """
        shown = f"{RESULTS}/{study}/{results_id}/{results.PROVENANCE_FILE}"
        path = self._store / RESULTS / study / results_id / results.PROVENANCE_FILE
        if not path.is_file():
            message = f"{shown} doesn't exist, so the results aren't there"
            raise DirectoryError(message)
        try:
            record = results.read(path, shown)
        except FormatError as error:
            raise DirectoryError(str(error)) from error
        if (record.identity.study, record.results_id) != (study, results_id):
            message = f"{shown} is that of {record.identity.study}/{record.results_id}"
            raise DirectoryError(message)
        return record

    def output(self, study: str, results_id: str, name: str) -> bytes:
        """Return the bytes of one of a results folder's tables."""
        expected = self.record(study, results_id).outputs.get(name)
        shown = f"{RESULTS}/{study}/{results_id}/{name}"
        if expected is None:
            message = f"{shown}: results have no such table"
            raise DirectoryError(message)
        try:
            data = (self._store / RESULTS / study / results_id / name).read_bytes()
        except FileNotFoundError as error:
            message = f"{shown} is missing, and the results' record lists it (DATA-3)"
            raise DirectoryError(message) from error
        if hashlib.sha256(data).hexdigest() != expected:
            message = (
                f"{shown} doesn't match its checksum in the results' record, so it"
                " changed after they were complete (DATA-3)"
            )
            raise DirectoryError(message)
        self._read.setdefault(results_id, (study, {}))[1][name] = expected
        return data
