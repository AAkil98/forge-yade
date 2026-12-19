# SPDX-License-Identifier: MIT
"""YADE's scene, read the same way by packings and protocols."""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np
from yade.wrapper import Sphere

if TYPE_CHECKING:
    from yade.wrapper import Omega

    from forge_yade.sim.files import Floats


def spheres(omega: Omega) -> tuple[Floats, Floats]:
    """Return the spheres' centres (n, 3) and radii (n,), in the order made."""
    found = [body for body in omega.bodies if isinstance(body.shape, Sphere)]
    centers = np.array([tuple(b.state.pos) for b in found], dtype=np.float64)
    radii = np.array([b.shape.radius for b in found], dtype=np.float64)
    return centers.reshape(-1, 3), radii
