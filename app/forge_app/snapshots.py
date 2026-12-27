# SPDX-License-Identifier: MIT
"""Snapshots of the specimen, read with VTK, and what they can be coloured by.

The run-directory contract's §1.1 says what a snapshot holds.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from vtkmodules.vtkIOXML import vtkXMLPolyDataReader

from forge_app.colours import BOTH_WAYS, RISING, Ramp
from forge_app.errors import CantOpenError

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    import numpy.typing as npt

    from forge_app.runs import Frame, Floats

SAMPLED = 9
"""How many snapshots are read to choose the ends of a colour scale."""

MOST_OF_THEM = 95
"""The share of the values, in %, that the ends of a scale take in: a few
spheres carry so much that the others would all look alike."""


@dataclass(frozen=True)
class Snapshot:
    """The specimen at one step: `n` spheres and `m` bonds."""

    time: float
    """The simulated time, in s."""
    centers: Floats
    """(n, 3), in m."""
    radii: Floats
    """(n,), in m."""
    damage: Floats
    """Each sphere's, (n,)."""
    stress: Floats
    """Each sphere's, (n, 6), in Pa."""
    components: tuple[str, ...]
    """The names of the stress's six components."""
    bonds: npt.NDArray[np.int64]
    """The two spheres that each bond joins, (m, 2)."""
    bond_damage: Floats
    """(m,)."""


@dataclass(frozen=True)
class Colouring:
    """What the spheres are coloured by, and the scale it's shown on."""

    name: str
    """Its short name, as the menu has it."""
    title: str
    """What it is, above the scale."""
    marks: tuple[str, str, str]
    """What's written at the scale's start, middle and end."""
    component: int | None
    """Which component of the stress; none for damage."""
    low: float
    high: float
    ramp: Ramp

    def values(self, snapshot: Snapshot) -> Floats:
        """Return each sphere's value, a stress in MPa."""
        if self.component is None:
            return snapshot.damage
        found: Floats = snapshot.stress[:, self.component] / MPA
        return found


MPA = 1e6

DAMAGE = Colouring(
    name="Damage",
    title="Damage: the mean of each sphere's bonds",
    marks=("0, whole", "0.5", "1, broken"),
    component=None,
    low=0.0,
    high=1.0,
    ramp=RISING,
)

BOND_DAMAGE = replace(DAMAGE, title="Damage of each bond")
"""The same scale, for the bonds themselves."""


def read_snapshot(path: Path) -> Snapshot:
    """Read a snapshot's file."""
    reader = vtkXMLPolyDataReader()
    # VTK writes to the terminal if a file isn't there, so that's asked first.
    if path.is_file() and reader.CanReadFile(str(path)):
        reader.SetFileName(str(path))
        reader.Update()
        found = reader.GetOutput()
        if not reader.GetErrorCode() and found.GetNumberOfPoints():
            spheres = found.GetPointData()
            stress = spheres.GetArray("stress")
            return Snapshot(
                time=found.GetFieldData().GetArray("TimeValue").GetValue(0),
                centers=vtk_to_numpy(found.GetPoints().GetData()),
                radii=vtk_to_numpy(spheres.GetArray("radius")),
                damage=vtk_to_numpy(spheres.GetArray("damage")),
                stress=vtk_to_numpy(stress),
                components=tuple(
                    stress.GetComponentName(index)
                    for index in range(stress.GetNumberOfComponents())
                ),
                bonds=vtk_to_numpy(found.GetLines().GetConnectivityArray()).reshape(
                    -1, 2
                ),
                bond_damage=vtk_to_numpy(found.GetCellData().GetArray("damage")),
            )
    raise CantOpenError(
        f"The snapshot {path.name} can't be read.",
        "The curve and the other snapshots aren't affected.",
        "Go on to another snapshot. If the folder was copied, copy it again.",
    )


def stress_colouring(
    component: int, components: Sequence[str], frames: Sequence[Frame]
) -> Colouring:
    """Return a scale for one component of the stress, the same for a whole run.

    It goes as far in tension as in compression, so grey is no stress.
    """
    places = np.linspace(0, len(frames) - 1, min(SAMPLED, len(frames)))
    largest = max(
        float(
            np.percentile(
                np.abs(read_snapshot(frames[place].path).stress[:, component]),
                MOST_OF_THEM,
            )
        )
        for place in places.round().astype(int)
    )
    end = _round_up(largest / MPA)
    name = f"Stress {components[component]}"
    along_an_axis = len(set(components[component])) == 1
    return Colouring(
        name=name,
        title=f"{name}: negative is compression, positive is tension"
        if along_an_axis
        else f"{name}: a shear stress",
        # Past its ends, the scale keeps the colour that it has there.
        marks=(f"-{end:g} MPa or less", "0", f"{end:g} MPa or more"),
        component=component,
        low=-end,
        high=end,
        ramp=BOTH_WAYS,
    )


def _round_up(value: float) -> float:
    """Return the next 1, 2 or 5 times a power of ten: 1 for 0."""
    if value <= 0:
        return 1.0
    power = 10.0 ** math.floor(math.log10(value))
    return next(step * power for step in (1, 2, 5, 10) if value <= step * power)

