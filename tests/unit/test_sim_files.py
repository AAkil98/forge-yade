# SPDX-License-Identifier: MIT
"""Unit tests of packing.npz, written and read (src/forge_yade/sim/files.py).

The module imports no YADE, so these run in the quick tier (QUAL-1). The
arrays are made up.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
import pytest

from forge_yade.sim import FailedError
from forge_yade.sim.files import read_packing, write_packing

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import numpy.typing as npt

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
    centers, radii = read_packing(first)
    assert np.array_equal(centers, CENTERS)
    assert np.array_equal(radii, RADII)
    assert first.read_bytes() == second.read_bytes()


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
    ],
)
def test_a_file_that_isnt_a_packings_arrays_is_refused(
    tmp_path: Path, write: Callable[[Path], None]
) -> None:
    """A run can't start from it, so it fails, naming the file (EXP-11)."""
    path = tmp_path / "packing.npz"
    write(path)
    with pytest.raises(FailedError, match=r"^packing\.npz") as failed:
        read_packing(path)
    assert (failed.value.reason, failed.value.step) == ("error", None)
