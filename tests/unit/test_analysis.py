# SPDX-License-Identifier: MIT
"""Unit tests of results, src/forge_yade/analysis/results.py, and the run reader.

They compute the results of the example study rate-check from a temporary
data store, filled with complete runs whose curves are made up (see
tests/unit/stores.py). Its plan has 2 variations of 3 replicates.
"""

from __future__ import annotations

import csv
import hashlib
import io
import shutil
import statistics
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade.analysis import results
from forge_yade.analysis.results import Built, ResultsError, build_results
from forge_yade.cli import planned_study
from forge_yade.config.study import load_study
from forge_yade.orchestration.plan import Plan, make_plan
from forge_yade.provenance.fingerprint import PACKAGE, analysis_fingerprint
from forge_yade.schemas.results import (
    METRICS_FILE,
    OUTPUTS,
    PROVENANCE_FILE,
    STATISTICS_FILE,
    metrics_columns,
    read,
    statistics_columns,
)
from forge_yade.store.directories import DirectoryError
from forge_yade.store.layout import init_store
from forge_yade.store.readers import RunReader
from tests.unit.kinds import COMPRESSION, copy_compression
from tests.unit.repos import git, make_repo
from tests.unit.stores import complete_run, series

if TYPE_CHECKING:
    from collections.abc import Sequence

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ENVIRONMENT = "sha256:" + "2" * 64
RESULTS = COMPRESSION.about.result_columns()
FIRST = "protocol.strain_rate=-0.05"
SECOND = "protocol.max_steps=20000000, protocol.strain_rate=-0.005"


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """Return a new, empty data store."""
    made = tmp_path / "store"
    made.mkdir()
    init_store(made, "the test's store")
    return made


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo, whose commit results record."""
    return make_repo(tmp_path / "repo")


def planned(store: Path, root: Path = EXAMPLES) -> Plan:
    """Return the example rate check's plan."""
    return make_plan(load_study(root, "rate-check"), store, ENVIRONMENT)


def peak(index: int) -> float:
    """Return the made-up peak stress of the plan's run at `index`, in Pa."""
    return 4.0e6 + 1.0e5 * index


def modulus(index: int) -> float:
    """Return the made-up modulus of the plan's run at `index`, in Pa."""
    return 2.0e9 + 1.0e7 * index


def complete(store: Path, indexes: Sequence[int]) -> list[str]:
    """Complete the plan's runs at `indexes`; return their IDs."""
    runs = planned(store).runs
    for index in indexes:
        complete_run(store, runs[index].inputs, series(peak(index), modulus(index)))
    return [runs[index].inputs.run_id for index in indexes]


def build(
    store: Path,
    repo: Path,
    package: Path = PACKAGE,
    environment: str = ENVIRONMENT,
    root: Path = EXAMPLES,
) -> Built:
    """Build the rate check's results from the store's complete runs."""
    return build_results(
        store,
        planned_study(load_study(root, "rate-check"), planned(store, root)),
        environment,
        repo,
        package,
    )


def table(path: Path) -> list[dict[str, str]]:
    """Return a CSV table's rows."""
    return list(csv.DictReader(io.StringIO(path.read_text(encoding="utf-8"))))


def contents(folder: Path) -> dict[str, bytes]:
    """Return every file under a folder, by path, with its bytes."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


# Writing results: DATA-7, ARCH-10 and decision 0013.


@pytest.mark.req("DATA-7", "ARCH-10")
def test_results_are_written_as_their_schema_says(store: Path, repo: Path) -> None:
    """Their record reads, and names what they were computed from."""
    ids = complete(store, range(6))
    built = build(store, repo)
    assert built.made
    assert built.runs == len(ids)
    assert built.folder == store / "results" / "rate-check" / built.results_id
    assert sorted(path.name for path in built.folder.iterdir()) == sorted(
        [*OUTPUTS, PROVENANCE_FILE]
    )
    record = read(built.folder / PROVENANCE_FILE)
    assert record.results_id == built.results_id
    assert [v.name for v in record.identity.variations] == [FIRST, SECOND]
    assert record.identity.run_ids() == set(ids)
    assert record.identity.analysis == analysis_fingerprint(COMPRESSION)
    assert record.identity.environment == ENVIRONMENT
    assert record.code.commit == git(repo, "rev-parse", "HEAD").strip()
    for name in OUTPUTS:
        data = (built.folder / name).read_bytes()
        assert record.outputs[name] == hashlib.sha256(data).hexdigest()
    for index, run_id in enumerate(ids):
        data = series(peak(index), modulus(index))
        assert record.read[run_id] == {"series.csv": hashlib.sha256(data).hexdigest()}


@pytest.mark.req("DATA-7", "DATA-5")
def test_metrics_have_a_row_per_complete_run(store: Path, repo: Path) -> None:
    """By variation, then replicate, with the curve's metrics as positive magnitudes."""
    ids = complete(store, [4, 0, 1, 2])
    folder = build(store, repo).folder
    header = (folder / METRICS_FILE).read_text(encoding="utf-8").splitlines()[0]
    assert header.split(",") == [c.name for c in metrics_columns(RESULTS)]
    rows = table(folder / METRICS_FILE)
    order = [0, 1, 2, 4]
    assert [row["run_id"] for row in rows] == [
        ids[[4, 0, 1, 2].index(i)] for i in order
    ]
    assert [(row["variation"], row["replicate"]) for row in rows] == [
        (FIRST, "1"),
        (FIRST, "2"),
        (FIRST, "3"),
        (SECOND, "2"),
    ]
    for index, row in zip(order, rows, strict=True):
        assert float(row["peak_stress"]) == pytest.approx(peak(index), rel=1e-12)
        strain = peak(index) / modulus(index)
        assert float(row["strain_at_peak"]) == pytest.approx(strain, rel=1e-12)
        assert float(row["elastic_modulus"]) == pytest.approx(modulus(index), rel=1e-9)


@pytest.mark.req("DATA-7", "DATA-5")
def test_statistics_are_each_variations_mean_and_deviation(
    store: Path, repo: Path
) -> None:
    """The sample's deviation (n - 1), left empty with one run (decision 0013)."""
    complete(store, [0, 1, 2, 3])
    folder = build(store, repo).folder
    header = (folder / STATISTICS_FILE).read_text(encoding="utf-8").splitlines()[0]
    assert header.split(",") == [c.name for c in statistics_columns(RESULTS)]
    metrics = table(folder / METRICS_FILE)
    first, second = table(folder / STATISTICS_FILE)
    assert (first["variation"], first["runs"]) == (FIRST, "3")
    for name in ("peak_stress", "strain_at_peak", "elastic_modulus"):
        values = [float(row[name]) for row in metrics if row["variation"] == FIRST]
        assert first[f"{name}_mean"] == repr(statistics.fmean(values))
        assert first[f"{name}_std"] == repr(statistics.stdev(values))
    assert (second["variation"], second["runs"]) == (SECOND, "1")
    assert second["peak_stress_mean"] == metrics[3]["peak_stress"]
    assert second["peak_stress_std"] == ""


@pytest.mark.req("DATA-7")
def test_a_variation_without_complete_runs_has_an_empty_row(
    store: Path, repo: Path
) -> None:
    """It's listed, with no runs and no values."""
    complete(store, [0, 1])
    rows = (build(store, repo).folder / STATISTICS_FILE).read_text().splitlines()
    assert rows[2] == f'"{SECOND}",0,,,,,,'


@pytest.mark.req("DATA-7", "EXP-7")
def test_building_them_again_changes_nothing(store: Path, repo: Path) -> None:
    """The same runs, code and environment give the same results ID."""
    complete(store, range(6))
    first = build(store, repo)
    before = contents(store)
    again = build(store, repo)
    assert (again.results_id, again.made) == (first.results_id, False)
    assert contents(store) == before


@pytest.mark.req("DATA-7", "DATA-4")
def test_new_complete_runs_give_new_results_beside_the_old(
    store: Path, repo: Path
) -> None:
    """Results never change: the earlier ones stay as they were."""
    complete(store, [0, 1, 2])
    first = build(store, repo)
    kept = contents(first.folder)
    complete(store, [3])
    second = build(store, repo)
    assert second.results_id != first.results_id
    assert contents(first.folder) == kept


@pytest.mark.req("DATA-7", "DATA-6")
def test_the_analysis_code_and_the_environment_change_the_id(
    store: Path, repo: Path, tmp_path: Path
) -> None:
    """A change to how results are written gives new ones (decision 0013)."""
    complete(store, range(6))
    copied = tmp_path / "forge_yade"
    shutil.copytree(PACKAGE / "analysis", copied / "analysis")
    shutil.copytree(PACKAGE / "schemas", copied / "schemas")
    first = build(store, repo, copied).results_id
    code = copied / "analysis" / "results.py"
    code.write_text(code.read_text() + "# changed\n")
    second = build(store, repo, copied).results_id
    third = build(store, repo, copied, "sha256:" + "3" * 64).results_id
    assert len({first, second, third}) == 3  # noqa: PLR2004 - three builds


@pytest.mark.req("DATA-7", "APP-37")
def test_a_changed_results_script_gives_new_results_from_the_same_runs(
    store: Path, repo: Path, tmp_path: Path
) -> None:
    """The results are computed again, and no simulation is."""
    complete(store, range(6))
    root = Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))
    script = copy_compression(root) / "results.py"
    first = build(store, repo, root=root)
    script.write_text(
        script.read_text().replace('"peak_stress": peak', '"peak_stress": 2 * peak')
    )
    second = build(store, repo, root=root)
    assert first.results_id != second.results_id
    assert (first.runs, second.runs) == (6, 6)
    before, after = (
        [float(row["peak_stress"]) for row in table(found.folder / METRICS_FILE)]
        for found in (first, second)
    )
    assert after == [2 * value for value in before]


@pytest.mark.req("DATA-7")
def test_computing_results_writes_nothing_but_them(store: Path, repo: Path) -> None:
    """No run, packing or anything else: analysis runs no simulation."""
    complete(store, range(6))
    before = contents(store)
    built = build(store, repo)
    after = contents(store)
    made = {name for name in after if name not in before}
    folder = built.folder.relative_to(store).as_posix()
    assert made == {f"{folder}/{name}" for name in [*OUTPUTS, PROVENANCE_FILE]}
    assert {name: after[name] for name in before} == before
    assert [path.name for path in built.folder.parent.iterdir()] == [built.results_id]


# What can't become results.


@pytest.mark.req("DATA-7")
def test_a_study_without_complete_runs_has_no_results(store: Path, repo: Path) -> None:
    """Nothing is written."""
    with pytest.raises(ResultsError, match="rate-check has no complete runs"):
        build(store, repo)
    assert not any((store / "results").iterdir())


@pytest.mark.req("DATA-3", "PAPER-1")
def test_a_series_changed_after_its_run_completed_is_refused(
    store: Path, repo: Path
) -> None:
    """Its checksum no longer matches; nothing is written."""
    [run_id] = complete(store, [0])
    path = store / "runs" / run_id / "series.csv"
    path.write_bytes(path.read_bytes().replace(b"\n0,", b"\n1,", 1))
    with pytest.raises(DirectoryError, match="doesn't match its checksum"):
        build(store, repo)
    assert not any((store / "results").iterdir())


@pytest.mark.req("DATA-7")
@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("step,time,strain,stress\n0,0.0,0.0,0.0\n", "its columns are"),
        ("step,time,axial_strain,axial_stress\n0,0.0,0.0,zero\n", "line 2 isn't"),
        ("step,time,axial_strain,axial_stress\n0,0.0,0.0,nan\n", "line 2 isn't 4"),
        ("step,time,axial_strain,axial_stress\n0,0.0,0.0\n", "line 2 isn't 4"),
        (
            "step,time,axial_strain,axial_stress\n0,0.0,0.0,0.0\n1,1.0,-0.001,-4e6\n",
            "0 row",
        ),
    ],
    ids=["columns", "not a number", "not finite", "short row", "no modulus"],
)
def test_a_curve_without_metrics_is_refused_naming_its_run(
    store: Path, repo: Path, text: str, message: str
) -> None:
    """With the file, and why; nothing is written."""
    inputs = planned(store).runs[0].inputs
    complete_run(store, inputs, text.encode())
    with pytest.raises(ResultsError, match=message) as refused:
        build(store, repo)
    assert str(refused.value).startswith(f"runs/{inputs.run_id}/series.csv: ")
    assert not any((store / "results").iterdir())


@pytest.mark.req("DATA-7")
def test_a_results_folder_without_its_record_is_refused(
    store: Path, repo: Path
) -> None:
    """It isn't whole results forge wrote, so a person has to look at it."""
    complete(store, range(6))
    built = build(store, repo)
    (built.folder / PROVENANCE_FILE).unlink()
    with pytest.raises(ResultsError, match=r"has no provenance\.json"):
        build(store, repo)


@pytest.mark.req("DATA-7")
def test_an_interrupted_write_leaves_nothing_in_place(
    store: Path, repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only a hidden folder, which the next build ignores (decision 0013)."""
    complete(store, range(6))

    def interrupted(*_: object) -> None:
        raise OSError

    with monkeypatch.context() as patched:
        patched.setattr(results, "write_record", interrupted)
        with pytest.raises(OSError):  # noqa: PT011 - the stand-in raises it bare
            build(store, repo)
    left = list((store / "results" / "rate-check").iterdir())
    assert [path.name.startswith(".") for path in left] == [True]
    built = build(store, repo)
    assert built.made
    assert read(built.folder / PROVENANCE_FILE).results_id == built.results_id


# The run reader: PAPER-1 and DATA-3.


@pytest.mark.req("PAPER-1", "REPRO-8")
def test_the_reader_records_each_file_it_read(store: Path) -> None:
    """With the checksum it was checked against."""
    first, second = complete(store, [0, 1])
    reader = RunReader(store)
    assert reader.read == {}
    data = reader.output(first, "series.csv")
    assert data == series(peak(0), modulus(0))
    assert reader.read == {first: {"series.csv": hashlib.sha256(data).hexdigest()}}
    assert second not in reader.read


@pytest.mark.req("PAPER-1", "DATA-3")
@pytest.mark.parametrize(
    ("which", "name", "message"),
    [
        ("complete", "outcome.json", "the run has no such output"),
        ("incomplete", "series.csv", "isn't complete"),
        ("missing", "series.csv", "is missing, and the run's record lists it"),
    ],
)
def test_the_reader_reads_only_a_complete_runs_outputs(
    store: Path, which: str, name: str, message: str
) -> None:
    """Listed in its record, and there."""
    runs = planned(store).runs
    [run_id] = complete(store, [0])
    if which == "incomplete":
        run_id = runs[1].inputs.run_id
        (store / "runs" / run_id).mkdir()
    if which == "missing":
        (store / "runs" / run_id / "series.csv").unlink()
    reader = RunReader(store)
    with pytest.raises(DirectoryError, match=message):
        reader.output(run_id, name)
    assert reader.read == {}
