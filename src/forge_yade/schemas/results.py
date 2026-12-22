# SPDX-License-Identifier: MIT
"""A study's results: `results/<study>/<results-id>/` (DATA-7, decision 0013).

Each results folder holds `metrics.csv`, `statistics.csv` and
`provenance.json`, and never changes once in place: rebuilding gives a new
ID, or the same folder. `provenance.json` is written last; a folder without
it isn't there. Readers refuse a version they don't know, and results of
an old version are rebuilt, not read (ARCH-11). Version 1 stopped
being a draft on 2026-12-22, when a committed exhibit first cited results.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, model_validator

from forge_yade.schemas.base import (
    Column,
    Digest,
    Integer,
    Model,
    Sha256,
    StudyName,
    Text,
    read_versioned,
)
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.run_directory import Code, RelativePath

if TYPE_CHECKING:
    from pathlib import Path

Format = Literal["results/1"]

FORMAT: Format = "results/1"
"""The format version this forge writes."""

READS = (FORMAT,)
"""Every format version this forge reads (ARCH-11)."""

METRICS_FILE = "metrics.csv"
"""Each complete run's metrics: its columns are `metrics_columns`'."""

STATISTICS_FILE = "statistics.csv"
"""Each variation's statistics: its columns are `statistics_columns`'."""

PROVENANCE_FILE = "provenance.json"
"""Written last: its presence means the results are complete."""

OUTPUTS = (METRICS_FILE, STATISTICS_FILE)
"""The files `provenance.json` holds the checksums of."""

Loading = Literal["uniaxial-compression"]
"""A loading type that results have metrics for."""

RUN_COLUMNS: tuple[Column, ...] = (
    Column(name="run_id", unit="1", meaning="The run's ID (EXP-6)."),
    Column(name="variation", unit="1", meaning="The variation's name (EXP-3)."),
    Column(name="replicate", unit="1", meaning="The replicate's number, from 1."),
)
"""The columns of `metrics.csv` that say which run a row is."""

METRICS: dict[str, tuple[Column, ...]] = {
    "uniaxial-compression": (
        Column(
            name="peak_stress",
            unit="Pa",
            meaning=(
                "The largest compressive axial stress, as a positive magnitude:"
                " the compressive strength."
            ),
        ),
        Column(
            name="strain_at_peak",
            unit="1",
            meaning=(
                "The compressive axial strain where the curve first reaches"
                " its peak, as a positive magnitude, measured from the"
                " platens' initial gap, seating included (decision 0011)."
            ),
        ),
        Column(
            name="elastic_modulus",
            unit="Pa",
            meaning=(
                "The least-squares slope of compressive stress against strain"
                " over the rows before the peak whose stress lies between 15 %"
                " and a third of the peak's, within EN 12390-13's bounds"
                " (analysis/metrics.py)."
            ),
        ),
    ),
}
"""Each loading type's metrics, in `metrics.csv`'s order. Compressive
quantities are positive magnitudes, unlike `series.csv` (decision 0013)."""


def metrics_columns(loading: str) -> tuple[Column, ...]:
    """Return the columns of `metrics.csv` for a loading type."""
    return RUN_COLUMNS + METRICS[loading]


def statistics_columns(loading: str) -> tuple[Column, ...]:
    """Return the columns of `statistics.csv` for a loading type.

    For each metric, its mean and its sample standard deviation (n - 1)
    across the variation's runs. A value that needs more runs than there
    are is left empty: the mean with no run, the deviation with one.
    """
    columns = [
        Column(name="variation", unit="1", meaning="The variation's name (EXP-3)."),
        Column(name="runs", unit="1", meaning="How many complete runs it has."),
    ]
    for metric in METRICS[loading]:
        columns += [
            Column(
                name=f"{metric.name}_mean",
                unit=metric.unit,
                meaning=f"The mean of {metric.name} over the variation's runs.",
            ),
            Column(
                name=f"{metric.name}_std",
                unit=metric.unit,
                meaning=(
                    f"The sample standard deviation (n - 1) of {metric.name}"
                    " over the variation's runs."
                ),
            ),
        ]
    return tuple(columns)


class ResultsRun(Model):
    """A complete run that the results were computed from."""

    replicate: Annotated[Integer, Field(ge=1)]
    """The replicate's number, from 1."""

    run_id: Sha256
    """The run's ID."""


class ResultsVariation(Model):
    """A variation of the study, with the complete runs it has."""

    name: Text
    """The variation's name (EXP-3)."""

    runs: list[ResultsRun]
    """Its complete runs, by replicate; none if it has none yet."""

    @model_validator(mode="after")
    def _by_replicate(self) -> Self:
        replicates = [run.replicate for run in self.runs]
        if replicates != sorted(set(replicates)):
            message = "runs are listed by replicate, each replicate once"
            raise ValueError(message)
        return self


class ResultsIdentity(Model):
    """What a results ID is the hash of (decision 0013)."""

    study: StudyName
    """The study's name: its folder in `studies/`."""

    loading: Loading
    """The study's loading type, which names its metrics."""

    variations: Annotated[list[ResultsVariation], Field(min_length=1)]
    """Every variation, in the study's order."""

    analysis: Sha256
    """The fingerprint of the analysis code and of this schema."""

    environment: Digest
    """The environment ID: the image the results were computed in."""

    @model_validator(mode="after")
    def _each_variation_and_run_once(self) -> Self:
        names = [variation.name for variation in self.variations]
        if len(set(names)) < len(names):
            message = "each variation is listed once"
            raise ValueError(message)
        ids = [run.run_id for variation in self.variations for run in variation.runs]
        if len(set(ids)) < len(ids):
            message = "each run is listed once"
            raise ValueError(message)
        return self

    def run_ids(self) -> set[str]:
        """Return the IDs of every run listed."""
        return {run.run_id for variation in self.variations for run in variation.runs}


class ResultsProvenance(Model):
    """A results folder's `provenance.json`: its presence means complete."""

    format: Format
    """The format version (decision 0013)."""

    results_id: Sha256
    """The results' ID: the hash of `identity`."""

    identity: ResultsIdentity
    """What the results were computed from."""

    code: Code
    """The code that computed them (REPRO-9)."""

    read: dict[Sha256, Annotated[dict[RelativePath, Sha256], Field(min_length=1)]]
    """For each run, by ID, the files read from its directory, with their
    checksums."""

    outputs: dict[RelativePath, Sha256]
    """The checksum of `metrics.csv` and of `statistics.csv`."""

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.results_id != identity_id(self.identity):
            message = "the ID doesn't match the identity, so the file was changed"
            raise ValueError(message)
        if set(self.read) != self.identity.run_ids():
            message = "read names other runs than the identity"
            raise ValueError(message)
        if set(self.outputs) != set(OUTPUTS):
            message = f"outputs must be exactly {', '.join(OUTPUTS)}"
            raise ValueError(message)
        return self


def read(path: Path, shown: str | None = None) -> ResultsProvenance:
    """Read a results folder's `provenance.json` (ARCH-11).

    A format version this forge doesn't read is refused first, with the
    file and the version named, before anything else is checked.
    """
    return read_versioned(path, ResultsProvenance, READS, shown)
