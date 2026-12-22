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
from typing import TYPE_CHECKING

from yade import Vector3, utils
from yade.wrapper import FrictMat

from forge_yade.sim import FailedError
from forge_yade.sim.scene import spheres

if TYPE_CHECKING:
    from collections.abc import Callable

    from yade.wrapper import Omega

    from forge_yade.schemas.catalog import Platens, UniaxialCompression

SPAN = 3.0
"""Each platen's width and depth, as multiples of the specimen's.

Not a setting: it changes nothing while every sphere stays on the platens
(decision 0011)."""

Row = tuple[int, float, float, float]
"""One row of `series.csv`: step, time, axial strain and axial stress."""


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


def place(omega: Omega, settings: Platens) -> Placed:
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
            young=settings.young,
            poisson=settings.poisson,
            frictionAngle=settings.friction_angle,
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


def compress(
    omega: Omega, protocol: UniaxialCompression, record: Callable[[Row], None]
) -> None:
    """Load the specimen until the test stops, recording a row as it goes.

    The first row is recorded before any loading, then one every
    `record_every` steps, until `ended` says the test has. Raises
    `FailedError` if it would otherwise pass `max_steps` (EXP-11).
    """
    placed = place(omega, protocol.platens)
    move(omega, placed, protocol.strain_rate)
    record(_row(omega, placed))
    peak = 0.0
    while True:
        if omega.iter + protocol.record_every > protocol.max_steps:
            message = (
                f"the test hadn't stopped at step {omega.iter}, and"
                f" {protocol.record_every} steps more would pass max_steps"
            )
            raise FailedError(reason="step-limit", message=message, step=omega.iter)
        omega.run(protocol.record_every, wait=True)
        row = _row(omega, placed)
        record(row)
        _, _, axial_strain, axial_stress = row
        peak = max(peak, -axial_stress)
        if ended(protocol, axial_strain, axial_stress, peak):
            return


def ended(
    protocol: UniaxialCompression, axial_strain: float, axial_stress: float, peak: float
) -> bool:
    """Return whether the test stops at a row with this strain and stress.

    It does once the strain reaches `stop_strain`, or once the stress falls
    strictly below `stop_after_peak` times `peak`, the largest compressive
    stress so far. While each platen touches a single sphere, off-centre, the
    specimen can rock away from them, and the stress falls long before its
    peak. So the second stop waits until the strain reaches `seating_strain`
    (decision 0016).
    """
    if axial_strain <= protocol.stop_strain:
        return True
    seating = protocol.seating_strain
    if seating is not None and axial_strain > seating:
        return False
    return -axial_stress < protocol.stop_after_peak * peak


def _row(omega: Omega, placed: Placed) -> Row:
    """Return the measurements of the scene as it is now."""
    return (omega.iter, omega.time, strain(omega, placed), stress(omega, placed))
