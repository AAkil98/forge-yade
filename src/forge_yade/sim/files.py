# SPDX-License-Identifier: MIT
"""The arrays of packing directories: `packing.npz` (decision 0009, DATA-5).

Plain NumPy, with no pickles, so anyone can read the files without YADE or
forge. This module imports no YADE, so it's tested in the quick tier.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from forge_yade.schemas.run_directory import PACKING_ARRAYS
from forge_yade.sim import FailedError

if TYPE_CHECKING:
    from pathlib import Path

    import numpy.typing as npt

Floats = np.ndarray[tuple[int, ...], np.dtype[np.float64]]


def write_packing(
    path: Path, centers: npt.NDArray[np.float64], radii: npt.NDArray[np.float64]
) -> None:
    """Write a packing's centres and radii. The same arrays give the same bytes."""
    with path.open("wb") as file:
        np.savez(file, centers=centers, radii=radii)


def read_packing(path: Path) -> tuple[Floats, Floats]:
    """Read a packing's centres and radii, as PACKING_ARRAYS defines them.

    Raises `FailedError` for a file that holds anything else, since a run
    can't start from it (EXP-11).
    """
    expected = sorted(array.name for array in PACKING_ARRAYS)
    try:
        with np.load(path, allow_pickle=False) as loaded:
            found = {name: loaded[name] for name in loaded.files}
    except (OSError, ValueError) as error:
        message = f"{path.name} isn't a packing's arrays: {error}"
        raise FailedError(reason="error", message=message, step=None) from error
    centers, radii = found.get("centers"), found.get("radii")
    if (
        sorted(found) != expected
        or centers is None
        or radii is None
        or centers.dtype != np.float64
        or radii.dtype != np.float64
        or radii.ndim != 1
        or not len(radii)
        or centers.shape != (len(radii), 3)
    ):
        shapes = {name: (str(a.dtype), a.shape) for name, a in sorted(found.items())}
        message = (
            f"{path.name} must hold float64 centers (n, 3) and radii (n,),"
            f" with n > 0; it holds {shapes}"
        )
        raise FailedError(reason="error", message=message, step=None)
    return centers, radii
