# SPDX-License-Identifier: MIT
"""Snapshots for the unit and simulation tests: read back with VTK, or none.

VTK's own reader opens them, the one that ParaView uses too (APP-26). Only the
dev image has it (decision 0033).
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from vtkmodules.util.numpy_support import vtk_to_numpy
from vtkmodules.vtkCommonExecutionModel import vtkStreamingDemandDrivenPipeline
from vtkmodules.vtkIOXML import vtkXMLPolyDataReader

from forge_yade.sim.snapshots import Snapshots

if TYPE_CHECKING:
    from pathlib import Path

    import numpy as np
    import numpy.typing as npt


class Untaken(Snapshots):
    """Snapshots that are never due, for tests of something else."""

    def __init__(self) -> None:
        """Make no folder, and save nothing."""

    @property
    def due(self) -> int:
        """A step that no test reaches."""
        return sys.maxsize


@dataclass(frozen=True)
class ReadBack:
    """What VTK reads from a snapshot's file."""

    points: npt.NDArray[np.float64]
    """The points, (n, 3)."""

    lines: npt.NDArray[np.int64]
    """The two points of each line, (m, 2)."""

    of_points: dict[str, npt.NDArray[np.float64]]
    """The arrays of the points, by name."""

    of_lines: dict[str, npt.NDArray[np.float64]]
    """The arrays of the lines, by name."""

    step: int
    """The step that the file names."""

    times: tuple[float, ...]
    """The times that VTK says the file is for, as ParaView's clock shows them."""

    components: tuple[str, ...]
    """The names of the stress's components."""


def read_back(path: Path) -> ReadBack:
    """Read a snapshot's file with VTK."""
    reader = vtkXMLPolyDataReader()
    assert reader.CanReadFile(str(path))
    reader.SetFileName(str(path))
    reader.Update()
    assert reader.GetErrorCode() == 0
    found = reader.GetOutput()
    lines = found.GetLines()
    # Each line has two points, no more: as many ends as twice the lines.
    assert lines.GetNumberOfConnectivityIds() == 2 * lines.GetNumberOfCells()
    assert lines.IsHomogeneous() in {0, 2}
    key = vtkStreamingDemandDrivenPipeline.TIME_STEPS()
    stress = found.GetPointData().GetArray("stress")
    return ReadBack(
        points=vtk_to_numpy(found.GetPoints().GetData()),
        lines=vtk_to_numpy(lines.GetConnectivityArray()).reshape(-1, 2),
        of_points=_arrays(found.GetPointData()),
        of_lines=_arrays(found.GetCellData()),
        step=int(found.GetFieldData().GetArray("step").GetValue(0)),
        times=tuple(reader.GetOutputInformation(0).Get(key) or ()),
        components=tuple(
            stress.GetComponentName(index)
            for index in range(stress.GetNumberOfComponents())
        ),
    )


def _arrays(data: Any) -> dict[str, npt.NDArray[np.float64]]:  # noqa: ANN401 - VTK's
    """Return the arrays of a file's points or lines."""
    return {
        data.GetArrayName(index): vtk_to_numpy(data.GetArray(index))
        for index in range(data.GetNumberOfArrays())
    }
