# SPDX-License-Identifier: MIT
"""The demo paper's exhibits: one figure and one value (PAPER-1)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from forge_yade.exhibits.builders import Exhibits

STUDY = "m1-cube-compression"


def build(exhibits: Exhibits) -> None:
    """Build the paper's exhibits, in the order it shows them."""
    exhibits.curves("stress-strain", STUDY, {"base": "AAC 500"})
    exhibits.value("peakStress", STUDY, "base", "peak_stress", "MPa")
