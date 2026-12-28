# SPDX-License-Identifier: MIT
"""Unit tests of the recorders, src/forge_yade/sim/recorders.py.

They need no YADE: the simulation tests record real measurements.
"""

from __future__ import annotations

import csv
import sys
from typing import TYPE_CHECKING

import pytest

from forge_yade.schemas.run_directory import SERIES_FILE
from forge_yade.sim.recorders import series

if TYPE_CHECKING:
    from pathlib import Path

COLUMNS = ["step", "time", "axial_strain", "axial_stress"]
AWKWARD = [
    (0, 0.0, -0.0, 0.1 + 0.2),
    (101, 5e-324, sys.float_info.max, -1 / 3),
    (2_000_000, 8.235731781087295e-07, -2.0570000000000003e-03, -4.594e6),
]
"""Rows whose floats a rounded format would change: the smallest
subnormal, the largest float, and values with 16 or 17 digits."""


@pytest.mark.req("DATA-5")
def test_a_series_reads_back_to_the_same_numbers(tmp_path: Path) -> None:
    """With any CSV reader: the shortest text that reads back as the value."""
    path = tmp_path / SERIES_FILE
    with series(path, COLUMNS) as record:
        for row in AWKWARD:
            record(row)
    with path.open(encoding="utf-8", newline="") as file:
        header, *rows = list(csv.reader(file))
    assert header == COLUMNS
    found = [(int(s), float(t), float(e), float(p)) for s, t, e, p in rows]
    assert found == AWKWARD
    assert [str(row[2]) for row in found][:2] == ["-0.0", "1.7976931348623157e+308"]


@pytest.mark.req("DATA-5")
def test_a_series_writes_steps_as_integers(tmp_path: Path) -> None:
    """A step is a count, so it has no decimal point."""
    path = tmp_path / SERIES_FILE
    with series(path, COLUMNS) as record:
        record(AWKWARD[2])
    assert path.read_text(encoding="utf-8").splitlines()[1].startswith("2000000,")


@pytest.mark.req("DATA-5")
def test_a_row_must_fill_the_columns(tmp_path: Path) -> None:
    """A row of the wrong length is refused before it's written."""
    path = tmp_path / SERIES_FILE
    with series(path, COLUMNS) as record, pytest.raises(ValueError, match="3 values"):
        record((1, 0.0, 0.0))
    assert path.read_text(encoding="utf-8").count("\n") == 1


@pytest.mark.req("ARCH-2")
def test_each_row_is_there_as_soon_as_its_given(tmp_path: Path) -> None:
    """Whole, for whoever follows the run, and not once Python's buffer is full."""
    path = tmp_path / SERIES_FILE
    with series(path, COLUMNS) as record:
        assert path.read_text(encoding="utf-8") == ",".join(COLUMNS) + "\n"
        for count, row in enumerate(AWKWARD, start=2):
            record(row)
            text = path.read_text(encoding="utf-8")
            assert (text.count("\n"), text[-1]) == (count, "\n")


@pytest.mark.req("ARCH-2")
def test_a_series_is_never_written_over(tmp_path: Path) -> None:
    """A run only writes new files: an existing one is refused, unchanged."""
    path = tmp_path / SERIES_FILE
    path.write_text("kept\n", encoding="utf-8")
    with pytest.raises(FileExistsError), series(path, COLUMNS):
        pass
    assert path.read_text(encoding="utf-8") == "kept\n"
