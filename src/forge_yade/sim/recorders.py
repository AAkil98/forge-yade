# SPDX-License-Identifier: MIT
"""Recorders: measurements written to the run directory (§7.2).

They import no YADE, so the quick tier tests them too.
"""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from forge_yade.schemas.run_directory import SERIES

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator, Sequence
    from pathlib import Path


@contextmanager
def series(path: Path, loading: str) -> Iterator[Callable[[Sequence[float]], None]]:
    """Write `series.csv`: a header, then each row given to the yielded writer.

    The header is the loading type's columns (`SERIES`). Integers are written
    as they are, and floats in the shortest form that reads back to the same
    float, so the file holds what was measured, to the bit. A file that
    already exists is refused: a run only writes new files.
    """
    columns = [column.name for column in SERIES[loading]]
    with path.open("x", encoding="utf-8", newline="") as file:
        file.write(",".join(columns) + "\n")

        def write(row: Sequence[float]) -> None:
            if len(row) != len(columns):
                message = f"a row of {len(row)} values, for {len(columns)} columns"
                raise ValueError(message)
            file.write(",".join(_text(value) for value in row) + "\n")

        yield write


def _text(value: float) -> str:
    """Return a value as written: an integer's digits, or a float's repr."""
    if isinstance(value, int):
        return str(value)
    return repr(float(value))
