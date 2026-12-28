# SPDX-License-Identifier: MIT
"""NumPy's arrays as VTK's, and back. VTK gives these functions no types."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from vtkmodules.util import numpy_support

if TYPE_CHECKING:
    import numpy as np
    import numpy.typing as npt
    from vtkmodules.vtkCommonCore import vtkDataArray, vtkIdTypeArray


def from_vtk(array: vtkDataArray) -> npt.NDArray[Any]:
    """Return VTK's array as one of NumPy's, without copying it."""
    found: npt.NDArray[Any] = numpy_support.vtk_to_numpy(array)  # type: ignore[no-untyped-call]  # VTK's
    return found


def to_vtk(values: npt.NDArray[np.floating[Any]]) -> vtkDataArray:
    """Return a copy of an array for VTK, which outlives the original."""
    made: vtkDataArray = numpy_support.numpy_to_vtk(values, deep=True)  # type: ignore[no-untyped-call]  # VTK's
    return made


def ids_to_vtk(values: npt.NDArray[np.int64]) -> vtkIdTypeArray:
    """Return a copy of an array of places in another, as VTK numbers them."""
    made: vtkIdTypeArray = numpy_support.numpy_to_vtkIdTypeArray(values, deep=True)  # type: ignore[no-untyped-call]  # VTK's
    return made
