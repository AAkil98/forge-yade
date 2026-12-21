# SPDX-License-Identifier: MIT
"""Unit tests of results folders' files (decision 0013).

They cover src/forge_yade/schemas/results.py, and read the example in
tests/examples/results/, one folder per format version that forge reads
(ARCH-11). The example's values are made up: two variations of the example
study `rate-check`, one of which has a single complete run.
"""

from __future__ import annotations

import copy
import csv
import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.schemas.base import FormatError
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.results import (
    METRICS,
    OUTPUTS,
    PROVENANCE_FILE,
    READS,
    ResultsIdentity,
    metrics_columns,
    read,
    statistics_columns,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    Change = Callable[[dict[str, Any]], object]
    """A change made in place to a record, or to its identity."""

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "results"
V1 = EXAMPLES / "1"
LOADING = "uniaxial-compression"


def provenance() -> dict[str, Any]:
    """Return the version-1 example's `provenance.json`, as data."""
    data: dict[str, Any] = json.loads(
        (V1 / PROVENANCE_FILE).read_text(encoding="utf-8")
    )
    return data


def written(tmp_path: Path, data: object) -> Path:
    """Write data as a `provenance.json`, and return its path."""
    path = tmp_path / PROVENANCE_FILE
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def rows(name: str) -> list[list[str]]:
    """Return a CSV file of the example, header first."""
    with (V1 / name).open(encoding="utf-8", newline="") as file:
        return list(csv.reader(file))


def with_identity(data: dict[str, Any], identity: dict[str, Any]) -> dict[str, Any]:
    """Return the provenance with another identity, its ID and `read` to match."""
    data = copy.deepcopy(data)
    checksum = next(iter(data["read"].values()))
    data["identity"] = identity
    data["results_id"] = identity_id(
        ResultsIdentity.model_validate_json(json.dumps(identity))
    )
    runs = [run["run_id"] for v in identity["variations"] for run in v["runs"]]
    data["read"] = {run: data["read"].get(run, checksum) for run in runs}
    return data


# Reading: ARCH-10, ARCH-11.


@pytest.mark.req("ARCH-10", "ARCH-11")
def test_the_example_reads() -> None:
    """Consumers read what the format says producers write."""
    found = read(V1 / PROVENANCE_FILE)
    assert found.identity.study == "rate-check"
    assert [len(v.runs) for v in found.identity.variations] == [3, 1]


@pytest.mark.req("ARCH-11")
def test_every_version_forge_reads_has_its_examples() -> None:
    """So no version forge still reads goes untried."""
    versions = {version.rsplit("/", 1)[1] for version in READS}
    assert {path.name for path in EXAMPLES.iterdir()} == versions


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize("version", ["results/2", "results/0", "run-directory/1", None])
def test_an_unknown_version_is_refused_with_the_file_and_version(
    tmp_path: Path, version: str | None
) -> None:
    """Before anything else in the file is checked: old results are rebuilt."""
    data = provenance()
    if version is None:
        del data["format"]
    else:
        data["format"] = version
    path = written(tmp_path, data)
    with pytest.raises(FormatError) as refused:
        read(path)
    assert str(refused.value).startswith(f"{path}: unknown format {version!r}")


# The results ID: DATA-6, as decision 0013 shapes it.


@pytest.mark.req("DATA-6")
@pytest.mark.parametrize(
    ("dotted", "value"),
    [
        ("study", "density-sweep"),
        ("variations.0.name", "protocol.strain_rate=-0.5"),
        ("variations.0.runs.2.replicate", 4),
        ("variations.0.runs.2.run_id", "0" * 64),
        ("analysis", "0" * 64),
        ("environment", "sha256:" + "0" * 64),
    ],
)
def test_an_identity_changed_after_its_id_was_computed_is_refused(
    tmp_path: Path, dotted: str, value: object
) -> None:
    """Every part of the identity is in the ID, and results are never edited."""
    data = provenance()
    *parents, last = ["identity", *dotted.split(".")]
    table: Any = data
    for key in parents:
        table = table[int(key)] if isinstance(table, list) else table[key]
    table[last] = value
    if dotted.endswith("run_id"):  # keep `read` naming the identity's runs
        data["read"]["0" * 64] = data["read"].pop(
            provenance()["identity"]["variations"][0]["runs"][2]["run_id"]
        )
    with pytest.raises(FormatError, match="doesn't match the identity"):
        read(written(tmp_path, data))


@pytest.mark.req("DATA-6")
def test_a_variation_with_no_complete_run_is_part_of_the_identity(
    tmp_path: Path,
) -> None:
    """It's listed with no runs, so its absence can't go unseen."""
    identity = provenance()["identity"]
    identity["variations"][1]["runs"] = []
    found = read(written(tmp_path, with_identity(provenance(), identity)))
    assert found.identity.variations[1].runs == []
    assert found.results_id != provenance()["results_id"]


# Consistency of the record: DATA-7's provenance, like an exhibit's.


@pytest.mark.req("DATA-7")
@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            lambda i: i["variations"][0]["runs"].reverse(),
            "runs are listed by replicate, each replicate once",
        ),
        (
            lambda i: i["variations"][0]["runs"][1].update(replicate=1),
            "runs are listed by replicate, each replicate once",
        ),
        (
            lambda i: i["variations"][1].update(name=i["variations"][0]["name"]),
            "each variation is listed once",
        ),
        (
            lambda i: i["variations"][1]["runs"][0].update(
                run_id=i["variations"][0]["runs"][0]["run_id"]
            ),
            "each run is listed once",
        ),
        (lambda i: i.update(variations=[]), "at least 1 item"),
    ],
)
def test_a_bad_identity_is_refused(
    tmp_path: Path, change: Change, message: str
) -> None:
    """Each variation once, each run once, in order: the ID stays canonical."""
    data = provenance()
    change(data["identity"])
    data["results_id"] = "0" * 64
    with pytest.raises(FormatError, match=message):
        read(written(tmp_path, data))


@pytest.mark.req("DATA-7")
@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d["read"].popitem(), "read names other runs than the identity"),
        (
            lambda d: d["read"].update({"0" * 64: {"series.csv": "0" * 64}}),
            "read names other runs than the identity",
        ),
        (lambda d: d["read"].update({next(iter(d["read"])): {}}), "at least 1 item"),
        (lambda d: d["outputs"].pop("statistics.csv"), "outputs must be exactly"),
        (
            lambda d: d["outputs"].update({"curves.csv": "0" * 64}),
            "outputs must be exactly",
        ),
        (lambda d: d["read"].update({"../escape": {}}), "String should match pattern"),
        (lambda d: d.update(created="2026-12-21T12:00:00Z"), "Extra inputs"),
    ],
)
def test_a_record_that_doesnt_hold_together_is_refused(
    tmp_path: Path, change: Change, message: str
) -> None:
    """It reads every run it names, and holds the checksums of both tables."""
    data = provenance()
    change(data)
    with pytest.raises(FormatError, match=message):
        read(written(tmp_path, data))


# The tables, as DATA-5 asks.


@pytest.mark.req("EXP-2")
@pytest.mark.parametrize("loading", sorted(METRICS))
def test_columns_are_named_once_each_with_a_unit(loading: str) -> None:
    """Each column is defined once, with its unit and meaning (DATA-5)."""
    for columns in (metrics_columns(loading), statistics_columns(loading)):
        names = [column.name for column in columns]
        assert len(set(names)) == len(names)
        assert all(column.unit and column.meaning for column in columns)


@pytest.mark.req("EXP-2")
def test_each_metric_has_its_mean_and_deviation_in_its_unit() -> None:
    """So each statistics column has one unit, whatever the metric (decision 0013)."""
    units = {column.name: column.unit for column in statistics_columns(LOADING)}
    for metric in METRICS[LOADING]:
        assert units[f"{metric.name}_mean"] == metric.unit
        assert units[f"{metric.name}_std"] == metric.unit


@pytest.mark.req("ARCH-10", "DATA-5")
def test_the_example_tables_read_with_csv_alone() -> None:
    """Headers are the columns, and each value is a number, or empty where allowed."""
    metrics = rows("metrics.csv")
    assert metrics[0] == [column.name for column in metrics_columns(LOADING)]
    assert all(float(value) >= 0 for row in metrics[1:] for value in row[3:])
    statistics = rows("statistics.csv")
    assert statistics[0] == [column.name for column in statistics_columns(LOADING)]
    for row in statistics[1:]:
        runs = int(row[1])
        for name, value in zip(statistics[0][2:], row[2:], strict=True):
            needed = 1 if name.endswith("_mean") else 2
            assert (value == "") == (runs < needed)
            assert value == "" or float(value) >= 0


@pytest.mark.req("ARCH-10")
def test_the_examples_checksums_are_its_tables() -> None:
    """`provenance.json` holds the checksum of each table, as written."""
    outputs = read(V1 / PROVENANCE_FILE).outputs
    for name in OUTPUTS:
        assert outputs[name] == hashlib.sha256((V1 / name).read_bytes()).hexdigest()
