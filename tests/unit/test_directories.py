# SPDX-License-Identifier: MIT
"""Unit tests of reading the states of run and packing directories.

They cover src/forge_yade/store/directories.py, as docs/interfaces/
run-directory.md §2 defines the states. They copy the examples in
tests/examples/run-directory/1/ into a temporary store, each into a folder
named by its ID, as the store's layout names them (§7.2).
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.store.directories import (
    DirectoryError,
    checksum,
    complete_packings,
    complete_runs,
    packing_state,
    run_state,
)

if TYPE_CHECKING:
    from collections.abc import Callable

V1 = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"
RUN_ID: str = json.loads((V1 / "complete-run/inputs.json").read_text())["run_id"]
PACKING_ID: str = json.loads((V1 / "packing/inputs.json").read_text())["packing_id"]
OTHER_ID = "f" * 64


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """Return a store's folders of runs and packings, both empty."""
    made = tmp_path / "store"
    (made / "runs").mkdir(parents=True)
    (made / "packings").mkdir()
    return made


def copied(store: Path, example: str, folder: str, name: str) -> Path:
    """Copy an example directory into the store, as `folder/name`."""
    return Path(shutil.copytree(V1 / example, store / folder / name))


def load(path: Path) -> dict[str, Any]:
    """Return a JSON file's contents."""
    data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
    return data


def complete_packing(store: Path) -> Path:
    """Copy the example packing in, with arrays that match its record.

    The example has no `packing.npz`, so the test writes one and records its
    checksum, as the launcher would.
    """
    directory = copied(store, "packing", "packings", PACKING_ID)
    arrays = b"made-up arrays"
    (directory / "packing.npz").write_bytes(arrays)
    record = load(directory / "provenance.json")
    record["outputs"] = {"packing.npz": hashlib.sha256(arrays).hexdigest()}
    (directory / "provenance.json").write_text(json.dumps(record), encoding="utf-8")
    return directory


@pytest.mark.req("EXP-10")
def test_a_run_with_no_directory_is_absent(store: Path) -> None:
    """Nothing has been done for it."""
    assert run_state(store, RUN_ID) == "absent"
    assert packing_state(store, PACKING_ID) == "absent"


@pytest.mark.req("EXP-10")
@pytest.mark.parametrize(
    "example", ["claimed-run", None], ids=["a claim", "inputs only"]
)
def test_a_run_neither_complete_nor_failed_is_started(
    store: Path, example: str | None
) -> None:
    """Running or interrupted: telling them apart would take a write."""
    if example is None:
        directory = store / "runs" / RUN_ID
        directory.mkdir()
        shutil.copy(V1 / "complete-run/inputs.json", directory)
    else:
        copied(store, example, "runs", RUN_ID)
    assert run_state(store, RUN_ID) == "started"


@pytest.mark.req("EXP-11")
def test_a_run_with_its_failure_recorded_is_failed(store: Path) -> None:
    """Its directory is kept, with the reason (EXP-11)."""
    copied(store, "failed-run", "runs", RUN_ID)
    assert run_state(store, RUN_ID) == "failed"


@pytest.mark.req("EXP-6")
def test_a_directory_whose_outputs_match_their_checksums_is_complete(
    store: Path,
) -> None:
    """The only state in which a run is skipped (EXP-6)."""
    copied(store, "complete-run", "runs", RUN_ID)
    complete_packing(store)
    assert run_state(store, RUN_ID) == "complete"
    assert packing_state(store, PACKING_ID) == "complete"


def change_series(directory: Path) -> None:
    """Change the run's series after it completed."""
    path = directory / "series.csv"
    path.write_text(path.read_text() + "1,0,0,0\n")


def remove_series(directory: Path) -> None:
    """Remove the run's series after it completed."""
    (directory / "series.csv").unlink()


@pytest.mark.req("DATA-3")
@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (
            change_series,
            "runs/{id}: series.csv doesn't match its checksum in provenance.json",
        ),
        (remove_series, "runs/{id}: series.csv is missing"),
    ],
    ids=["an output changed", "an output removed"],
)
def test_a_complete_directory_that_changed_is_an_error(
    store: Path, damage: Callable[[Path], None], message: str
) -> None:
    """Complete directories never change, so a person has to look at it."""
    damage(copied(store, "complete-run", "runs", RUN_ID))
    with pytest.raises(DirectoryError, match=message.format(id=RUN_ID)):
        run_state(store, RUN_ID)


@pytest.mark.req("DATA-3")
def test_a_directory_named_by_another_id_is_an_error(store: Path) -> None:
    """Directories are named by their IDs."""
    copied(store, "complete-run", "runs", OTHER_ID)
    with pytest.raises(DirectoryError, match=f"provenance.json is that of {RUN_ID}"):
        run_state(store, OTHER_ID)


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize(
    ("example", "name"),
    [("complete-run", "provenance.json"), ("failed-run", "failure.json")],
)
def test_a_record_forge_cant_read_is_an_error_naming_it(
    store: Path, example: str, name: str
) -> None:
    """Named from the store, not by the container's path."""
    directory = copied(store, example, "runs", RUN_ID)
    record = load(directory / name)
    record["format"] = "run-directory/2"
    (directory / name).write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(DirectoryError) as raised:
        run_state(store, RUN_ID)
    assert str(raised.value).startswith(
        f"runs/{RUN_ID}/{name}: unknown format 'run-directory/2'"
    )


@pytest.mark.req("EXP-10")
def test_only_complete_directories_are_listed(store: Path) -> None:
    """Readers treat a directory without provenance.json as not there."""
    copied(store, "complete-run", "runs", RUN_ID)
    copied(store, "failed-run", "runs", OTHER_ID)
    copied(store, "claimed-run", "runs", "e" * 64)
    complete_packing(store)
    (store / "packings" / OTHER_ID).mkdir()
    assert [record.run_id for record in complete_runs(store)] == [RUN_ID]
    assert [record.packing_id for record in complete_packings(store)] == [PACKING_ID]


@pytest.mark.req("EXP-10")
def test_a_store_without_runs_or_packings_lists_none(tmp_path: Path) -> None:
    """Its folders aren't there yet: nothing has run."""
    assert list(complete_runs(tmp_path)) == []
    assert list(complete_packings(tmp_path)) == []


@pytest.mark.req("DATA-6")
def test_a_checksum_is_the_files_sha256(tmp_path: Path) -> None:
    """In lowercase hex, read in chunks for large files."""
    path = tmp_path / "large.bin"
    data = bytes(range(256)) * 10_000
    path.write_bytes(data)
    assert checksum(path) == hashlib.sha256(data).hexdigest()
