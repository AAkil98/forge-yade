# SPDX-License-Identifier: MIT
"""The files the simulation reads and writes besides its outputs' recorders.

- `packing.npz`, a packing directory's arrays (decision 0009, DATA-5): plain
  NumPy, with no pickles, so anyone can read the files without YADE or
  forge. A run reads it by ID and checksum (decision 0012).
- `outcome.json`, how the simulation ended (decision 0012).

This module imports no YADE, so it's tested in the quick tier.
"""

from __future__ import annotations

import hashlib
import io
import os
import tempfile
import zipfile
from pathlib import Path
from typing import TYPE_CHECKING, NoReturn

import numpy as np

from forge_yade.schemas.base import FormatError
from forge_yade.schemas.run_directory import (
    OUTCOME_FILE,
    PACKING_ARRAYS,
    PACKING_FILE,
    PROVENANCE_FILE,
    PackingProvenance,
    read,
)
from forge_yade.sim import FailedError

if TYPE_CHECKING:
    import numpy.typing as npt

    from forge_yade.schemas.run_directory import Outcome

Floats = np.ndarray[tuple[int, ...], np.dtype[np.float64]]


def write_packing(
    path: Path, centers: npt.NDArray[np.float64], radii: npt.NDArray[np.float64]
) -> None:
    """Write a packing's centres and radii. The same arrays give the same bytes."""
    with path.open("wb") as file:
        np.savez(file, centers=centers, radii=radii)


def packing_bytes(directory: Path, packing_id: str) -> bytes:
    """Return the bytes of a complete packing's `packing.npz` (ARCH-2).

    `directory` must hold packing `packing_id`, be complete, and still hold
    the bytes its `provenance.json` has the checksum of (decision 0012). Raises
    `FailedError` otherwise, since a run can't start from it (EXP-11).
    """
    record = directory / PROVENANCE_FILE
    if not record.is_file():
        _fail(f"{directory.name} isn't a complete packing: it has no {PROVENANCE_FILE}")
    try:
        provenance = read(record, PackingProvenance)
    except FormatError as error:
        _fail(str(error))
    if provenance.packing_id != packing_id:
        _fail(
            f"{directory.name}/{PROVENANCE_FILE} is that of packing"
            f" {provenance.packing_id}, and the inputs name {packing_id}"
        )
    expected = provenance.outputs.get(PACKING_FILE)
    if expected is None:
        _fail(f"{directory.name}/{PROVENANCE_FILE} has no checksum of {PACKING_FILE}")
    try:
        data = (directory / PACKING_FILE).read_bytes()
    except OSError as error:
        _fail(f"{directory.name}/{PACKING_FILE} can't be read: {error}")
    if hashlib.sha256(data).hexdigest() != expected:
        _fail(
            f"{directory.name}/{PACKING_FILE} doesn't match its checksum in"
            f" {PROVENANCE_FILE}, so it changed after the packing was complete"
        )
    return data


def read_packing(data: bytes) -> tuple[Floats, Floats]:
    """Read a packing's centres and radii from `packing.npz`'s bytes.

    The arrays are as PACKING_ARRAYS defines them. Raises `FailedError` for
    bytes that hold anything else, since a run can't start from them
    (EXP-11).
    """
    expected = sorted(array.name for array in PACKING_ARRAYS)
    try:
        loaded = np.load(io.BytesIO(data), allow_pickle=False)
        if not isinstance(loaded, np.lib.npyio.NpzFile):
            _fail(f"{PACKING_FILE} isn't a packing's arrays: it holds one array")
        with loaded:
            found = {name: loaded[name] for name in loaded.files}
    except (OSError, ValueError, zipfile.BadZipFile) as error:
        _fail(f"{PACKING_FILE} isn't a packing's arrays: {error}", error)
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
        _fail(
            f"{PACKING_FILE} must hold float64 centers (n, 3) and radii (n,),"
            f" with n > 0; it holds {shapes}"
        )
    return centers, radii


def write_outcome(directory: Path, outcome: Outcome) -> None:
    """Write `outcome.json` into `directory`, whole or not at all (decision 0012).

    It goes through a temporary file in the same folder, flushed to disk and
    then renamed, so the launcher never reads half of it.
    """
    text = outcome.model_dump_json(indent=2, exclude_none=True) + "\n"
    with tempfile.NamedTemporaryFile(
        "w",
        encoding="utf-8",
        dir=directory,
        prefix=f"{OUTCOME_FILE}.tmp-",
        delete=False,
    ) as file:
        temporary = Path(file.name)
        try:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            temporary.unlink()
            raise
    temporary.replace(directory / OUTCOME_FILE)


def _fail(message: str, cause: BaseException | None = None) -> NoReturn:
    """Raise the `FailedError` of a simulation that can't start (EXP-11)."""
    raise FailedError(reason="error", message=message, step=None) from cause
