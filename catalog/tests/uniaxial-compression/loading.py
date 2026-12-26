# SPDX-License-Identifier: MIT
"""Uniaxial compression along z, between two platens (decisions 0011, 0016).

The platens are boxes of YADE's `FrictMat`, placed on the outermost spheres.
They move toward each other at a constant speed; the sides are free. The
axial strain is the change in their gap over the initial gap, and the axial
stress their mean force over the specimen's initial cross-section: both
nominal, and negative in compression.

A NaN in CPM's contacts aborts YADE itself (exit status 134) before any
check here could see it, so a blow-up is the launcher's to record (EXP-11).
"""

from __future__ import annotations

import dataclasses
from typing import TYPE_CHECKING, Any

from yade import Vector3, utils
from yade.wrapper import FrictMat

from forge_yade.sim.scene import spheres

if TYPE_CHECKING:
    from collections.abc import Mapping

    from yade.wrapper import Omega

    from forge_yade.sim.loading import Run

SPAN = 3.0
"""Each platen's width and depth, as multiples of the specimen's.

Not a setting: it changes nothing while every sphere stays on the platens
(decision 0011)."""


@dataclasses.dataclass(frozen=True)
class Placed:
    """The platens as placed: their bodies, and what the measures divide by."""

    bottom: int
    """The lower platen's body ID."""

    top: int
    """The upper platen's body ID."""

    half_thickness: float
    """Half each platen's thickness: the largest sphere's radius, so no
    sphere can reach a platen's middle. Not a setting, for the same reason
    as `SPAN`."""

    height: float
    """The platens' initial gap: the specimen's initial height."""

    area: float
    """The specimen's initial cross-section: its width times its depth,
    measured from the spheres."""


def load(omega: Omega, settings: Mapping[str, Any], run: Run) -> None:
    """Load the specimen until the test stops, recording a row as it goes.

    The first row is recorded before any loading, then one every
    `record_every` steps, until `ended` says the test has.
    """
    placed = place(omega, settings["platens"])
    move(omega, placed, settings["strain_rate"])
    run.record(axial_strain=strain(omega, placed), axial_stress=stress(omega, placed))
    peak = 0.0
    while True:
        run.advance(settings["record_every"])
        axial_strain, axial_stress = strain(omega, placed), stress(omega, placed)
        run.record(axial_strain=axial_strain, axial_stress=axial_stress)
        peak = max(peak, -axial_stress)
        if ended(settings, axial_strain, axial_stress, peak):
            return


def place(omega: Omega, settings: Mapping[str, float]) -> Placed:
    """Add the platens, touching the lowest and the highest sphere, at rest.

    Centred on the specimen, they span `SPAN` times its width and depth.
    """
    centers, radii = spheres(omega)
    low = (centers - radii[:, None]).min(axis=0)
    high = (centers + radii[:, None]).max(axis=0)
    width, depth = float(high[0] - low[0]), float(high[1] - low[1])
    middle_x, middle_y = float(low[0] + high[0]) / 2, float(low[1] + high[1]) / 2
    half = float(radii.max())
    material = omega.materials.append(
        FrictMat(
            young=settings["young"],
            poisson=settings["poisson"],
            frictionAngle=settings["friction_angle"],
        )
    )
    extents = (SPAN * width / 2, SPAN * depth / 2, half)
    bottom, top = (
        omega.bodies.append(
            utils.box((middle_x, middle_y, z), extents, fixed=True, material=material)
        )
        for z in (float(low[2]) - half, float(high[2]) + half)
    )
    placed = Placed(bottom, top, half, height=0.0, area=width * depth)
    return dataclasses.replace(placed, height=gap(omega, placed))


def move(omega: Omega, placed: Placed, strain_rate: float) -> None:
    """Move the platens toward each other, each at half the strain rate.

    The rate is relative to the initial gap; a rate of 0 stops them.
    """
    speed = -strain_rate * placed.height / 2
    omega.bodies[placed.bottom].state.vel = Vector3(0, 0, speed)
    omega.bodies[placed.top].state.vel = Vector3(0, 0, -speed)


def gap(omega: Omega, placed: Placed) -> float:
    """Return the distance between the platens' inner faces."""
    bottom = omega.bodies[placed.bottom].state.pos[2] + placed.half_thickness
    top = omega.bodies[placed.top].state.pos[2] - placed.half_thickness
    return float(top - bottom)


def strain(omega: Omega, placed: Placed) -> float:
    """Return the axial strain: the gap's change over the initial gap."""
    return (gap(omega, placed) - placed.height) / placed.height


def stress(omega: Omega, placed: Placed) -> float:
    """Return the axial stress: the platens' mean force over the cross-section.

    The forces are those of the last step.
    """
    bottom = omega.forces.f(placed.bottom)[2]
    top = omega.forces.f(placed.top)[2]
    return float(bottom - top) / (2 * placed.area)


def ended(
    settings: Mapping[str, Any], axial_strain: float, axial_stress: float, peak: float
) -> bool:
    """Return whether the test stops at a row with this strain and stress.

    It does once the strain reaches `stop_strain`, or once the stress falls
    strictly below `stop_after_peak` times `peak`, the largest compressive
    stress so far. While each platen touches a single sphere, off-centre, the
    specimen can rock away from them, and the stress falls long before its
    peak. So the second stop waits until the strain reaches `seating_strain`
    (decision 0016).
    """
    if axial_strain <= settings["stop_strain"]:
        return True
    if axial_strain > settings["seating_strain"]:
        return False
    return bool(-axial_stress < settings["stop_after_peak"] * peak)
