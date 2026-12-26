# SPDX-License-Identifier: MIT
"""Snapshots: the whole specimen at some of a run's steps (APP-26, decision 0033).

Each is a file in VTK's XML format for points and lines, which ParaView opens
as it is: a point is a sphere, and a line a bond. `docs/interfaces/run-directory.md`
says what they hold, and the schemas define it.

This module imports no YADE, so the quick tier tests it too: what a snapshot
holds is read from YADE's scene in `specimen.py`.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from forge_yade.schemas.run_directory import STRESS_COMPONENTS, snapshot_name

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    import numpy.typing as npt

    from forge_yade.sim.files import Floats

FIRST_INTERVAL = 100
"""The steps from one snapshot to the next, until there are `MOST`."""

MOST = 100
"""The most snapshots that a run keeps."""


@dataclass(frozen=True)
class Snapshot:
    """The specimen at one step: `n` spheres, and `m` bonds between them."""

    step: int
    """The step it was read at."""

    time: float
    """The simulated time, in s."""

    centers: Floats
    """The spheres' centres, (n, 3), in m."""

    radii: Floats
    """Their radii, (n,), in m."""

    stress: Floats
    """Their mean stresses, (n, 6), in Pa, in `STRESS_COMPONENTS`' order."""

    bonds: npt.NDArray[np.int64]
    """The two spheres that each bond joins, (m, 2), as rows of `centers`."""

    damage: Floats
    """Each bond's damage, (m,): from 0, whole, to 1, broken."""

    def sphere_damage(self) -> Floats:
        """Return the mean damage of each sphere's bonds, (n,): 0 with none."""
        ends = self.bonds.ravel()
        count = np.bincount(ends, minlength=len(self.radii))
        total = np.bincount(ends, np.repeat(self.damage, 2), len(self.radii))
        mean: Floats = total / np.maximum(count, 1)
        return mean


class Snapshots:
    """The snapshots that a run keeps: enough for any test, and never too many.

    How long a test will take isn't known, so they start close together. Once
    `MOST` are kept and another is due, every second one is deleted, and from
    then on they're taken half as often. So those kept are always evenly
    spaced, and a test of `FIRST_INTERVAL * MOST / 2` steps or more ends with
    over half of `MOST`.
    """

    def __init__(self, folder: Path, read: Callable[[], Snapshot]) -> None:
        """Make the folder, and save the first of what `read` returns."""
        self._folder = folder
        self._read = read
        self._interval = FIRST_INTERVAL
        folder.mkdir()
        self._steps = [self._save()]

    @property
    def due(self) -> int:
        """The step that the next one is due at."""
        return self._steps[0] + len(self._steps) * self._interval

    def take(self) -> None:
        """Save the specimen, at the step that's due."""
        self._make_room()
        self._steps.append(self._save())

    def finish(self) -> None:
        """Save the specimen as the test left it, unless it's saved already.

        It's the last one: it needn't be at a step that was due.
        """
        end = self._read()
        if end.step != self._steps[-1]:
            self._make_room()
            write(self._folder / snapshot_name(end.step), end)

    def _save(self) -> int:
        """Save the specimen as it is, and return its step."""
        snapshot = self._read()
        write(self._folder / snapshot_name(snapshot.step), snapshot)
        return snapshot.step

    def _make_room(self) -> None:
        """Delete every second one if there are `MOST`, and take half as many."""
        if len(self._steps) < MOST:
            return
        for step in self._steps[1::2]:
            (self._folder / snapshot_name(step)).unlink()
        self._steps = self._steps[::2]
        self._interval *= 2


def write(path: Path, snapshot: Snapshot) -> None:
    """Write a snapshot's file, complete from the moment it has its name.

    Its numbers are the snapshot's, to the bit (DATA-5).
    """
    data = _Arrays()
    points = data.add("Points", snapshot.centers)
    radius = data.add("radius", snapshot.radii)
    of_spheres = data.add("damage", snapshot.sphere_damage())
    stress = data.add("stress", snapshot.stress, STRESS_COMPONENTS)
    of_bonds = data.add("damage", snapshot.damage)
    ends = data.add("connectivity", snapshot.bonds.ravel())
    offsets = data.add("offsets", np.arange(1, len(snapshot.bonds) + 1) * 2)
    # `repr` gives the shortest text that reads back as the same number.
    head = f"""\
<?xml version="1.0"?>
<VTKFile type="PolyData" version="1.0" byte_order="LittleEndian" \
header_type="UInt64" compressor="vtkZLibDataCompressor">
<PolyData>
<FieldData>
<DataArray type="Float64" Name="TimeValue" NumberOfTuples="1" format="ascii">\
{float(snapshot.time)!r}</DataArray>
<DataArray type="Int64" Name="step" NumberOfTuples="1" format="ascii">\
{snapshot.step}</DataArray>
</FieldData>
<Piece NumberOfPoints="{len(snapshot.radii)}" NumberOfVerts="0" \
NumberOfLines="{len(snapshot.bonds)}" NumberOfStrips="0" NumberOfPolys="0">
<PointData Scalars="damage">
{radius}{of_spheres}{stress}</PointData>
<CellData Scalars="damage">
{of_bonds}</CellData>
<Points>
{points}</Points>
<Lines>
{ends}{offsets}</Lines>
</Piece>
</PolyData>
<AppendedData encoding="raw">
_"""
    partial = path.with_name(f"{path.name}.tmp")
    with partial.open("xb") as file:
        file.write(head.encode("ascii"))
        file.writelines(data.blocks)
        file.write(b"\n</AppendedData>\n</VTKFile>\n")
    partial.replace(path)


class _Arrays:
    """The arrays at the end of a VTK file, each compressed as one block."""

    def __init__(self) -> None:
        """Start without any."""
        self.blocks: list[bytes] = []
        """What the file holds of each."""

        self._length = 0

    def add(
        self,
        name: str,
        values: npt.NDArray[np.float64 | np.int64],
        components: tuple[str, ...] = (),
    ) -> str:
        """Add an array, and return the XML element that says where it is.

        VTK reads four numbers before the data: how many blocks there are, their
        size, that of a last one that's smaller, and each one's compressed size.
        """
        kind = "Int64" if values.dtype.kind == "i" else "Float64"
        raw = values.astype(values.dtype.newbyteorder("<")).tobytes()
        packed = zlib.compress(raw) if raw else b""
        sizes = [1, len(raw), 0, len(packed)] if raw else [0, 0, 0]
        offset = self._length
        self.blocks.append(np.array(sizes, dtype="<u8").tobytes() + packed)
        self._length += len(self.blocks[-1])
        width = values.shape[1] if values.ndim > 1 else 1
        names = "".join(
            f' ComponentName{index}="{component}"'
            for index, component in enumerate(components)
        )
        return (
            f'<DataArray type="{kind}" Name="{name}" NumberOfComponents="{width}"'
            f'{names} format="appended" offset="{offset}"/>\n'
        )
