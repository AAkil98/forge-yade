# SPDX-License-Identifier: MIT
"""A study's results, computed from its complete runs (DATA-7, decision 0013).

Results live in `results/<study>/<results-id>/` and never change. Their ID
is the hash of what they're computed from: the study, its kind of test,
each variation's complete runs, the analysis code's fingerprint and the
environment. So whether a study's results are current is known from its
plan, before anything is read, and computing them again where they exist
does nothing (EXP-7). The test's plugin computes them from each run's curve
(CAL-2, decision 0031).

A new results folder is written hidden, as `.<results-id>.tmp-<random>`
beside its place, with `provenance.json` last, then renamed into place in
one step. Analysis runs no simulation: it reads only complete runs, through
the store's readers, which check each file against its checksum.
"""

from __future__ import annotations

import csv
import hashlib
import io
import math
import os
import secrets
import shutil
import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from forge_yade.provenance.fingerprint import PACKAGE, analysis_fingerprint
from forge_yade.provenance.records import code, write_record
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.results import (
    FORMAT,
    METRICS_FILE,
    PROVENANCE_FILE,
    RUN_COLUMNS,
    STATISTICS_FILE,
    ResultsIdentity,
    ResultsProvenance,
    ResultsRun,
    ResultsVariation,
    metrics_columns,
    read,
    statistics_columns,
)
from forge_yade.schemas.run_directory import SERIES_FILE
from forge_yade.store.directories import RESULTS, run_state
from forge_yade.store.readers import RunReader, results_record, results_table

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from pathlib import Path

    from forge_yade.analysis.agreement import Values
    from forge_yade.schemas.base import Column
    from forge_yade.schemas.plugins import KindOfTest

    Metrics = dict[str, Values]
    """Each result's values, by name, in the order of the test's `test.toml`."""


class ResultsError(Exception):
    """Results that can't be computed; the message says why."""


@dataclass(frozen=True)
class PlannedVariation:
    """A variation of a study, with the runs its plan has, by replicate."""

    name: str
    """The variation's name (EXP-3)."""

    runs: tuple[tuple[int, str], ...]
    """Each planned run's replicate and ID, by replicate."""

    settings: Mapping[str, Any]
    """Its test's settings, each with its value."""

    specimen: Mapping[str, Any]
    """Its specimen's shape: the kind, and the dimensions in metres."""


@dataclass(frozen=True)
class PlannedStudy:
    """A study, as its plan has it: what its results are computed from."""

    name: str
    """The study's name: its folder in `studies/`."""

    kind: KindOfTest
    """Its kind of test, which computes its results."""

    variations: tuple[PlannedVariation, ...]
    """Its variations, in its order."""


@dataclass(frozen=True)
class Built:
    """A study's results, as `build_results` found or made them."""

    results_id: str
    """Their ID."""

    folder: Path
    """Their folder: `results/<study>/<results-id>/` in the store."""

    made: bool
    """Whether they were made now, rather than found already there."""

    runs: int
    """How many complete runs they were computed from."""


def build_results(
    store: Path,
    study: PlannedStudy,
    environment: str,
    repo: Path,
    package: Path = PACKAGE,
) -> Built:
    """Compute a study's results from its complete runs, unless they're there.

    `store` is a folder already checked to be a data store, and
    `environment` the image computing the results. `repo` is the checkout
    whose commit the record names, and `package` the package whose
    analysis code is fingerprinted.
    """
    identity = _identity(store, study, environment, package)
    runs = len(identity.run_ids())
    if not runs:
        message = f"{study.name} has no complete runs to compute results from"
        raise ResultsError(message)
    results_id = identity_id(identity)
    parent = store / RESULTS / study.name
    folder = parent / results_id
    if folder.exists():
        _check(folder)
        return Built(results_id, folder, made=False, runs=runs)
    reader = RunReader(store)
    rows = [
        (planned.name, run, _metrics(reader, run.run_id, study.kind, planned))
        for planned, variation in zip(
            study.variations, identity.variations, strict=True
        )
        for run in variation.runs
    ]
    columns = study.kind.about.result_columns()
    tables = {
        METRICS_FILE: _metrics_table(columns, rows),
        STATISTICS_FILE: _statistics_table(columns, identity, rows),
    }
    record = ResultsProvenance(
        format=FORMAT,
        results_id=results_id,
        identity=identity,
        code=code(repo),
        read=reader.read,
        outputs={
            name: hashlib.sha256(data).hexdigest() for name, data in tables.items()
        },
    )
    parent.mkdir(parents=True, exist_ok=True)
    made = _write(parent, results_id, tables, record)
    return Built(results_id, folder, made=made, runs=runs)


def run_metrics(store: Path, study: PlannedStudy) -> Metrics:
    """Return the metrics of a study's complete runs, without writing anything."""
    reader = RunReader(store)
    found: Metrics = {
        name: {variation.name: {} for variation in study.variations}
        for name in study.kind.about.results
    }
    for variation in study.variations:
        for replicate, run_id in variation.runs:
            if run_state(store, run_id) == "complete":
                metrics = _metrics(reader, run_id, study.kind, variation)
                for name, value in metrics.items():
                    found[name][variation.name][replicate] = value
    return found


def results_metrics(folder: Path, shown: str) -> tuple[ResultsIdentity, Metrics]:
    """Return the metrics that a results folder holds, wherever it is.

    With them comes what they were computed from. Its files are checked
    against their checksums; `shown` is how messages name the folder.
    """
    record = results_record(folder, shown)
    identity = record.identity
    data = results_table(folder, record, METRICS_FILE, shown)
    # The names are the file's own: the test's plugin may have changed since.
    names, *lines = csv.reader(io.StringIO(data.decode("utf-8")))
    rows = {(row[1], int(row[2]), row[0]): row for row in lines}
    listed = [
        (variation.name, run.replicate, run.run_id)
        for variation in identity.variations
        for run in variation.runs
    ]
    if sorted(rows) != sorted(listed):
        message = f"{shown}/{METRICS_FILE} lists other runs than its record"
        raise ResultsError(message)
    return identity, {
        name: {
            variation.name: {
                run.replicate: float(
                    rows[variation.name, run.replicate, run.run_id][column]
                )
                for run in variation.runs
            }
            for variation in identity.variations
        }
        for column, name in enumerate(names)
        if column >= len(RUN_COLUMNS)
    }


def _identity(
    store: Path, study: PlannedStudy, environment: str, package: Path
) -> ResultsIdentity:
    """Return what the results are computed from: the complete runs, among others."""
    return ResultsIdentity(
        study=study.name,
        loading=study.kind.name,
        variations=[
            ResultsVariation(
                name=variation.name,
                runs=[
                    ResultsRun(replicate=replicate, run_id=run_id)
                    for replicate, run_id in variation.runs
                    if run_state(store, run_id) == "complete"
                ],
            )
            for variation in study.variations
        ],
        analysis=analysis_fingerprint(study.kind, package),
        environment=environment,
    )


def _check(folder: Path) -> None:
    """Check that a results folder already there is whole: its record reads."""
    shown = f"{RESULTS}/{folder.parent.name}/{folder.name}"
    if not (folder / PROVENANCE_FILE).is_file():
        message = (
            f"{shown} has no {PROVENANCE_FILE}, so it isn't results forge wrote:"
            " a person has to look at it"
        )
        raise ResultsError(message)
    try:
        read(folder / PROVENANCE_FILE, f"{shown}/{PROVENANCE_FILE}")
    except FormatError as error:
        raise ResultsError(str(error)) from error


def _metrics(
    reader: RunReader, run_id: str, kind: KindOfTest, variation: PlannedVariation
) -> dict[str, float]:
    """Return a complete run's results, computed from its `series.csv`."""
    shown = f"runs/{run_id}/{SERIES_FILE}"
    columns = _curve(reader.output(run_id, SERIES_FILE), kind, shown)
    # The plugin gets what a lab's curve has too, so no steps or times (CAL-2).
    curve = {name: columns[name] for name in kind.about.measures}
    try:
        return kind.results(curve, variation.settings, variation.specimen)
    except ValueError as error:
        message = f"{shown}: {error}"
        raise ResultsError(message) from error


def _curve(data: bytes, kind: KindOfTest, shown: str) -> dict[str, list[float]]:
    """Return a `series.csv`'s columns, by name, checked to be finite numbers."""
    rows = csv.reader(io.StringIO(data.decode("utf-8")))
    names = [column.name for column in kind.about.series_columns()]
    header = next(rows, [])
    if header != names:
        message = f"{shown}: its columns are {header}, not {names}"
        raise ResultsError(message)
    columns: dict[str, list[float]] = {name: [] for name in names}
    for number, row in enumerate(rows, start=2):
        try:
            values = [float(value) for value in row]
        except ValueError as error:
            message = f"{shown}: line {number} isn't numbers: {error}"
            raise ResultsError(message) from error
        if len(values) != len(names) or not all(map(math.isfinite, values)):
            message = f"{shown}: line {number} isn't {len(names)} finite numbers"
            raise ResultsError(message)
        for name, value in zip(names, values, strict=True):
            columns[name].append(value)
    return columns


Row = tuple[str, ResultsRun, dict[str, float]]
"""A row of `metrics.csv`: the variation, the run, and its metrics."""


def _metrics_table(results: Sequence[Column], rows: list[Row]) -> bytes:
    """Return `metrics.csv`: a row per complete run, by variation, then replicate."""
    names = [result.name for result in results]
    body = [
        [run.run_id, variation, str(run.replicate), *(repr(found[n]) for n in names)]
        for variation, run, found in rows
    ]
    return _table(metrics_columns(results), body)


def _statistics_table(
    results: Sequence[Column], identity: ResultsIdentity, rows: list[Row]
) -> bytes:
    """Return `statistics.csv`: each variation's mean and deviation per metric.

    A value that needs more runs than there are is left empty: the mean
    with no run, the deviation with one (decision 0013).
    """
    body = []
    for variation in identity.variations:
        found = [metrics for name, _, metrics in rows if name == variation.name]
        line = [variation.name, str(len(found))]
        for result in results:
            values = [metrics[result.name] for metrics in found]
            line.append(repr(statistics.fmean(values)) if values else "")
            line.append(repr(statistics.stdev(values)) if len(values) > 1 else "")
        body.append(line)
    return _table(statistics_columns(results), body)


def _table(columns: Sequence[Column], body: list[list[str]]) -> bytes:
    """Return a CSV table: its header, from the columns' names, then its rows."""
    text = io.StringIO()
    writer = csv.writer(text, lineterminator="\n")
    writer.writerow([column.name for column in columns])
    writer.writerows(body)
    return text.getvalue().encode("utf-8")


def _write(
    parent: Path, results_id: str, tables: dict[str, bytes], record: ResultsProvenance
) -> bool:
    """Write a results folder hidden, record last, then rename it into place.

    Return False if another `forge results` put the same results there first.
    """
    hidden = parent / f".{results_id}.tmp-{secrets.token_hex(8)}"
    hidden.mkdir()
    for name, data in tables.items():
        with (hidden / name).open("wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
    write_record(hidden / PROVENANCE_FILE, record)
    try:
        hidden.rename(parent / results_id)
    except OSError:
        if not (parent / results_id / PROVENANCE_FILE).is_file():
            raise
        shutil.rmtree(hidden)
        return False
    return True
