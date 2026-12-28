# SPDX-License-Identifier: MIT
"""The specimen in 3D: VTK, drawing inside Qt's own graphics widget.

The widget that VTK ships for Qt repaints without end on a Mac, so this one
replaces it (the interface's spec, §3.3).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, cast

import numpy as np
import shiboken6
import vtkmodules.vtkRenderingOpenGL2  # noqa: F401 - how VTK finds what draws
from PySide6.QtCore import QPointF, Qt, Signal
from PySide6.QtGui import (
    QMouseEvent,
    QOffscreenSurface,
    QOpenGLContext,
    QSurfaceFormat,
    QWheelEvent,
)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from vtkmodules.vtkCommonCore import vtkCommand, vtkLookupTable, vtkPoints
from vtkmodules.vtkCommonDataModel import vtkCellArray, vtkPlane, vtkPolyData
from vtkmodules.vtkRenderingCore import vtkActor, vtkPolyDataMapper, vtkRenderer
from vtkmodules.vtkRenderingOpenGL2 import (
    vtkGenericOpenGLRenderWindow,
    vtkOpenGLSphereMapper,
)

from forge_app.arrays import ids_to_vtk, to_vtk
from forge_app.colours import shades
from forge_app.snapshots import DAMAGE

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    from forge_app.runs import Floats
    from forge_app.snapshots import Colouring, Snapshot

NEEDED = (3, 2)
"""The version of OpenGL that VTK needs. With an older one, it crashes."""

BOND_WIDTH = 3.0
"""How wide a bond is drawn, in points of the screen."""

DEGREES_PER_POINT = 0.4
"""How far the specimen turns as the mouse is dragged."""

ZOOM_PER_NOTCH = 1.1


def surface_format() -> QSurfaceFormat:
    """Return the drawing surface that VTK needs, to set before Qt starts."""
    form = QSurfaceFormat()
    form.setVersion(*NEEDED)
    form.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
    form.setDepthBufferSize(24)
    return form


@dataclass(frozen=True)
class Look:
    """How the specimen is shown."""

    colouring: Colouring = DAMAGE
    bonds: bool = False
    """The bonds, coloured by their damage, instead of the spheres."""
    movement: int = 1
    """How many times larger the movements are drawn than they are."""
    cut: float | None = None
    """How deep it's cut open, from 0 to 1; none if it's whole."""


class SpecimenView(QOpenGLWidget):
    """The specimen, which the mouse turns, moves and zooms."""

    unable = Signal()
    """This computer's graphics can't draw it. It stays empty, and does no harm."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Start with nothing to show."""
        super().__init__(parent)
        self.setMinimumSize(320, 320)
        self.setAccessibleName("The specimen")
        self._window = vtkGenericOpenGLRenderWindow()
        self._window.SetOwnContext(0)
        self._window.SetFrameBlitModeToBlitToCurrent()
        self._renderer = vtkRenderer()
        # VTK's smoothing, FXAA, stays off: with Linux's Mesa, all came out black.
        # Without this it's see-through, and the window's own colour is added.
        self._renderer.SetBackgroundAlpha(1.0)
        self._window.AddRenderer(self._renderer)
        self._table = vtkLookupTable()
        self._plane = vtkPlane()
        self._plane.SetNormal(0, 1, 0)
        self._spheres = vtkOpenGLSphereMapper()
        self._spheres.SetScaleArray("radius")
        self._bonds = vtkPolyDataMapper()
        self._actors = []
        for mapper in (self._spheres, self._bonds):
            mapper.SetLookupTable(self._table)
            actor = vtkActor()
            actor.SetMapper(mapper)
            self._renderer.AddActor(actor)
            self._actors.append(actor)
        self._actors[1].GetProperty().RenderLinesAsTubesOn()
        self._able = False
        self._start: Snapshot | None = None
        self._dragged_from = QPointF()

    def start(self, first: Snapshot) -> None:
        """Take a specimen, before its test: what later movements start from."""
        self._start = first
        low = (first.centers - first.radii[:, None]).min(axis=0)
        high = (first.centers + first.radii[:, None]).max(axis=0)
        self._box = (low, high)

    def present(self, snapshot: Snapshot, look: Look) -> None:
        """Show the specimen as it is in a snapshot."""
        if self._start is None:
            return
        rest = self._start.centers
        places = rest + look.movement * (snapshot.centers - rest)
        points = vtkPoints()
        points.SetData(to_vtk(places))
        if look.bonds:
            self._bonds.SetInputData(_bonds(points, snapshot))
        else:
            values = look.colouring.values(snapshot)
            self._spheres.SetInputData(_spheres(points, snapshot.radii, values))
        colouring = DAMAGE if look.bonds else look.colouring
        self._colour(colouring)
        self._actors[0].SetVisibility(not look.bonds)
        self._actors[1].SetVisibility(look.bonds)
        for mapper in (self._spheres, self._bonds):
            mapper.SetScalarRange(colouring.low, colouring.high)
            mapper.RemoveAllClippingPlanes()
            if look.cut is not None:
                mapper.AddClippingPlane(self._plane)
        if look.cut is not None:
            low, high = self._box
            self._plane.SetOrigin(*(low + look.cut * (high - low)))
        self.update()

    def set_background(self, colour: tuple[float, float, float]) -> None:
        """Take the window's colour, light or dark."""
        self._renderer.SetBackground(*colour)
        self.update()

    def look_from_the_front(self) -> None:
        """Go back to the first view: from the front, a little above and aside."""
        if self._start is None:
            return
        low, high = self._box
        middle, size = (low + high) / 2, float(np.linalg.norm(high - low))
        camera = self._renderer.GetActiveCamera()
        camera.SetFocalPoint(*middle)
        camera.SetPosition(*(middle + size * np.array([0.9, -2.0, 0.7])))
        camera.SetViewUp(0, 0, 1)
        # Room for what flies off, and the same view for every snapshot.
        grown = 0.04 * (high - low)
        box = np.stack([low - grown, high + grown], 1).ravel()
        self._renderer.ResetCamera(*box)
        camera.Zoom(1.25)
        self._moved()

    def turn(self, across: float, up: float) -> None:
        """Turn the specimen, in degrees."""
        camera = self._renderer.GetActiveCamera()
        camera.Azimuth(-across)
        camera.Elevation(up)
        camera.OrthogonalizeViewUp()
        self._moved()

    def zoom(self, factor: float) -> None:
        """Come nearer, or go further if the factor is below 1."""
        self._renderer.GetActiveCamera().Dolly(factor)
        self._moved()

    def move(self, across: float, up: float) -> None:  # type: ignore[override]  # Qt's own places the widget, which its layout does here
        """Move the specimen on the screen, in points."""
        camera = self._renderer.GetActiveCamera()
        focus, place = np.array(camera.GetFocalPoint()), np.array(camera.GetPosition())
        ahead, above = focus - place, np.array(camera.GetViewUp())
        distance = float(np.linalg.norm(ahead))
        aside = np.cross(ahead / distance, above)
        # What a point of the screen is worth at the specimen's distance.
        angle = np.radians(camera.GetViewAngle()) / 2
        scale = 2 * distance * float(np.tan(angle)) / max(self.height(), 1)
        shift = scale * (up * above - across * aside)
        camera.SetFocalPoint(*(focus + shift))
        camera.SetPosition(*(place + shift))
        self._moved()

    def _moved(self) -> None:
        """Draw again after the camera has moved."""
        self._renderer.ResetCameraClippingRange()
        self.update()

    def _colour(self, colouring: Colouring) -> None:
        """Fill the table that turns a value into a colour."""
        found = shades(colouring.ramp)
        self._table.SetNumberOfTableValues(len(found))
        for index, (red, green, blue) in enumerate(found):
            self._table.SetTableValue(index, red, green, blue, 1.0)
        self._table.SetTableRange(colouring.low, colouring.high)

    def _make_current(self, *_: object) -> None:
        """Tell VTK that Qt's drawing surface is the current one."""
        if QOpenGLContext.currentContext() is not self.context():
            self.makeCurrent()
        self._window.SetIsCurrent(True)  # noqa: FBT003 - VTK takes no names

    # What Qt calls, by the names that it gives them.

    def initializeGL(self) -> None:  # noqa: N802 - Qt's name
        """Get VTK ready, and have it let go before Qt's surface does."""
        self._able = self.context().format().version() >= NEEDED
        if not self._able:
            self.unable.emit()
            return
        # VTK asks for the surface with one, and whether it has it with the other.
        self._window.AddObserver(vtkCommand.WindowMakeCurrentEvent, self._make_current)
        self._window.AddObserver(vtkCommand.WindowIsCurrentEvent, self._make_current)
        self._window.SetReadyForRendering(True)  # noqa: FBT003 - VTK takes no names
        self._make_current()
        self._window.OpenGLInit()
        context = self.context()
        # Not a method: Qt calls none of a widget that is being destroyed.
        (address,) = shiboken6.getCppPointer(context)
        context.aboutToBeDestroyed.connect(partial(_let_go, self._window, address))

    def paintGL(self) -> None:  # noqa: N802 - Qt's name
        """Draw, at the screen's own resolution."""
        if not self._able:
            return
        ratio = self.devicePixelRatio()
        self._window.SetSize(round(self.width() * ratio), round(self.height() * ratio))
        self._actors[1].GetProperty().SetLineWidth(BOND_WIDTH * ratio)
        self._window.Render()

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Remember where a drag starts."""
        self._dragged_from = event.position()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Turn it with the left button; move it with another, or with Shift."""
        moved = event.position() - self._dragged_from
        self._dragged_from = event.position()
        shifted = event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        if event.buttons() == Qt.MouseButton.LeftButton and not shifted:
            self.turn(moved.x() * DEGREES_PER_POINT, moved.y() * DEGREES_PER_POINT)
        elif event.buttons():
            self.move(moved.x(), -moved.y())

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt's name
        """Go back to the first view."""
        event.accept()
        self.look_from_the_front()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt's name
        """Zoom."""
        self.zoom(ZOOM_PER_NOTCH ** (event.angleDelta().y() / 120))


def _let_go(window: vtkGenericOpenGLRenderWindow, address: int) -> None:
    """Free what VTK holds on the graphics chip, while its context is there.

    Left to itself, VTK does it whenever Python frees the window, in the context
    that is current by then. Things have the same numbers in every context, so
    it would delete another window's.
    """
    # The context outlives the widget, but Python's hold on it doesn't.
    context = cast("QOpenGLContext", shiboken6.wrapInstance(address, QOpenGLContext))
    # The widget's own surface may be gone. One made earlier would be too: as the
    # app ends, Python frees what it owns first.
    surface = QOffscreenSurface()
    surface.setFormat(context.format())
    surface.create()
    window.RemoveAllObservers()
    context.makeCurrent(surface)
    window.SetIsCurrent(True)  # noqa: FBT003 - VTK takes no names
    window.Finalize()
    window.SetReadyForRendering(False)  # noqa: FBT003 - VTK takes no names
    context.doneCurrent()


def _spheres(points: vtkPoints, radii: Floats, values: Floats) -> vtkPolyData:
    """Return the spheres as VTK's mapper wants them: a dot for each."""
    data = vtkPolyData()
    data.SetPoints(points)
    dots = vtkCellArray()
    ids = np.arange(len(radii), dtype=np.int64)
    dots.SetData(1, ids_to_vtk(ids))
    data.SetVerts(dots)
    # The mapper takes 32-bit radii only: with 64 bits, VTK 9.7.3 crashes.
    radius = to_vtk(radii.astype(np.float32))
    radius.SetName("radius")
    data.GetPointData().AddArray(radius)
    data.GetPointData().SetScalars(to_vtk(values))
    return data


def _bonds(points: vtkPoints, snapshot: Snapshot) -> vtkPolyData:
    """Return the bonds as lines, each with its damage."""
    data = vtkPolyData()
    data.SetPoints(points)
    lines = vtkCellArray()
    lines.SetData(2, ids_to_vtk(snapshot.bonds.ravel()))
    data.SetLines(lines)
    data.GetCellData().SetScalars(to_vtk(snapshot.bond_damage))
    return data
