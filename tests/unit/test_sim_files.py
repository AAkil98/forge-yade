# SPDX-License-Identifier: MIT
"""Unit tests of the simulation's files (src/forge_yade/sim/files.py).

packing.npz, written and read, and read by checksum; outcome.json, written.
The module imports no YADE, so these run in the quick tier (QUAL-1). The
arrays are made up.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pytest

from forge_yade.schemas.run_directory import (
    OUTCOME_FILE,
    PACKING_FILE,
    PROVENANCE_FILE,
    Outcome,
    read,
)
from forge_yade.sim import FailedError
from forge_yade.sim.files import (
    packing_bytes,
    read_packing,
    write_outcome,
    write_packing,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    import numpy.typing as npt

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"

CENTERS = np.array([[0.1, 0.2, 0.3], [1 / 3, 2 / 3, 0.7]], dtype=np.float64)
RADII = np.array([0.01, 0.0125], dtype=np.float64)


@pytest.mark.req("DATA-5", "REPRO-10")
def test_a_packing_reads_back_exactly_and_writes_the_same_bytes(
    tmp_path: Path,
) -> None:
    """Numbers come back bit for bit, and the file has no time stamp in it."""
    first, second = tmp_path / "first.npz", tmp_path / "second.npz"
    write_packing(first, CENTERS, RADII)
    write_packing(second, CENTERS.copy(), RADII.copy())
    centers, radii = read_packing(first.read_bytes())
    assert np.array_equal(centers, CENTERS)
    assert np.array_equal(radii, RADII)
    assert first.read_bytes() == second.read_bytes()


def one_array(path: Path) -> None:
    """Write an .npy file, which holds one array, at `path` as it is."""
    with path.open("wb") as file:
        np.save(file, CENTERS)


def saved(**arrays: npt.ArrayLike) -> Callable[[Path], None]:
    """Return a writer of an .npz file with these arrays, pickles allowed."""
    return lambda path: np.savez(path, allow_pickle=True, **arrays)


@pytest.mark.req("EXP-11", "DATA-5")
@pytest.mark.parametrize(
    "write",
    [
        pytest.param(saved(centers=CENTERS), id="no radii"),
        pytest.param(saved(centers=CENTERS, radii=RADII, ids=RADII), id="extra"),
        pytest.param(saved(centers=CENTERS.astype(np.float32), radii=RADII), id="f32"),
        pytest.param(saved(centers=CENTERS, radii=RADII[:1]), id="lengths differ"),
        pytest.param(saved(centers=CENTERS[:, :2], radii=RADII), id="2D centres"),
        pytest.param(saved(centers=CENTERS[:0], radii=RADII[:0]), id="no spheres"),
        pytest.param(saved(centers=CENTERS, radii=RADII[0]), id="radii not a list"),
        pytest.param(
            saved(centers=CENTERS, radii=np.array([0.01, None], dtype=object)),
            id="a pickle",
        ),
        pytest.param(lambda path: path.write_bytes(b"not a zip"), id="not npz"),
        pytest.param(one_array, id="one array: npy"),
        pytest.param(lambda path: path.write_bytes(packed(path)[:200]), id="cut short"),
    ],
)
def test_a_file_that_isnt_a_packings_arrays_is_refused(
    tmp_path: Path, write: Callable[[Path], None]
) -> None:
    """A run can't start from it, so it fails, naming the file (EXP-11)."""
    path = tmp_path / "packing.npz"
    write(path)
    with pytest.raises(FailedError, match=r"^packing\.npz") as failed:
        read_packing(path.read_bytes())
    assert (failed.value.reason, failed.value.step) == ("error", None)


def packed(path: Path) -> bytes:
    """Return the bytes of a packing of the made-up arrays, written next to `path`."""
    other = path.with_name("whole.npz")
    write_packing(other, CENTERS, RADII)
    return other.read_bytes()


# Tests of a packing read by its checksum, for ARCH-2 and decision 0012.


@pytest.fixture
def packing(tmp_path: Path) -> Path:
    """Return a complete packing directory of the made-up arrays.

    Its provenance is the example's, with their checksum.
    """
    directory = tmp_path / "packing"
    shutil.copytree(EXAMPLES / "packing", directory)
    write_packing(directory / PACKING_FILE, CENTERS, RADII)
    record = directory / PROVENANCE_FILE
    data = json.loads(record.read_text(encoding="utf-8"))
    checksum = hashlib.sha256((directory / PACKING_FILE).read_bytes()).hexdigest()
    data["outputs"] = {PACKING_FILE: checksum}
    record.write_text(json.dumps(data), encoding="utf-8")
    return directory


def packing_id(directory: Path) -> str:
    """Return the ID of the packing in `directory`, as its provenance gives it."""
    found = json.loads((directory / PROVENANCE_FILE).read_text(encoding="utf-8"))
    return str(found["packing_id"])


@pytest.mark.req("ARCH-2")
def test_a_complete_packing_is_read_by_its_id_and_checksum(packing: Path) -> None:
    """The bytes returned are the file's, and they read back as its arrays."""
    data = packing_bytes(packing, packing_id(packing))
    assert data == (packing / PACKING_FILE).read_bytes()
    centers, radii = read_packing(data)
    assert np.array_equal(centers, CENTERS)
    assert np.array_equal(radii, RADII)


def changed(path: Path) -> None:
    """Flip one bit of the file's last byte."""
    data = bytearray(path.read_bytes())
    data[-1] ^= 1
    path.write_bytes(bytes(data))


@pytest.mark.req("ARCH-2", "EXP-11")
@pytest.mark.parametrize(
    ("spoil", "problem"),
    [
        pytest.param(
            lambda d: (d / PROVENANCE_FILE).unlink(),
            "isn't a complete packing",
            id="not complete",
        ),
        pytest.param(
            lambda d: changed(d / PACKING_FILE),
            "doesn't match its checksum",
            id="changed",
        ),
        pytest.param(
            lambda d: (d / PACKING_FILE).unlink(), "can't be read", id="no arrays"
        ),
        pytest.param(
            lambda d: (d / PROVENANCE_FILE).write_text("{}", encoding="utf-8"),
            "unknown format",
            id="unreadable record",
        ),
    ],
)
def test_a_packing_that_cant_be_trusted_fails_the_run(
    packing: Path, spoil: Callable[[Path], None], problem: str
) -> None:
    """It names the packing and what's wrong, and the run can't start (EXP-11)."""
    found = packing_id(packing)
    spoil(packing)
    with pytest.raises(FailedError, match=problem) as failed:
        packing_bytes(packing, found)
    assert (failed.value.reason, failed.value.step) == ("error", None)
    assert packing.name in str(failed.value)


@pytest.mark.req("ARCH-2")
def test_another_packings_record_fails_the_run(packing: Path) -> None:
    """The record must be that of the packing the run's inputs name."""
    other = "0" * 64
    with pytest.raises(FailedError, match=f"and the inputs name {other}"):
        packing_bytes(packing, other)


# Tests of outcome.json, for decision 0012.


@pytest.mark.req("ARCH-10", "REPRO-7")
@pytest.mark.parametrize("example", ["complete-run", "failed-run", "packing"])
def test_an_outcome_is_written_as_the_examples_are(
    tmp_path: Path, example: str
) -> None:
    """Written from what it holds, each example outcome gives its own bytes."""
    path = EXAMPLES / example / OUTCOME_FILE
    write_outcome(tmp_path, read(path, Outcome))
    assert (tmp_path / OUTCOME_FILE).read_bytes() == path.read_bytes()


@pytest.mark.req("EXP-11")
def test_an_outcome_leaves_no_temporary_file(tmp_path: Path) -> None:
    """The outcome is the only file written: the temporary one was renamed."""
    write_outcome(tmp_path, read(EXAMPLES / "failed-run" / OUTCOME_FILE, Outcome))
    assert [path.name for path in tmp_path.iterdir()] == [OUTCOME_FILE]
