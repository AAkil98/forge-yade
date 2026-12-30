# SPDX-License-Identifier: MIT
"""Colours: the window's, light and dark, and the scales of the specimen."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np
from PySide6.QtGui import QColor

if TYPE_CHECKING:
    import numpy.typing as npt


@dataclass(frozen=True)
class Theme:
    """The window's colours, by what they're for."""

    surface: str
    ink: str
    second_ink: str
    grid: str
    axis: str
    line: str
    """A curve."""
    faint_line: str
    """The part of a curve that's still to come."""
    series: tuple[str, ...]
    """What tells a study's variations apart, in the order of its file. Next to each
    other they can also be told apart by people who see colours differently, so the
    order matters. There are no more: a ninth would look like one of these."""


LIGHT = Theme(
    surface="#ffffff",
    ink="#191919",
    second_ink="#666666",
    grid="#e7e7e7",
    axis="#c2c2c2",
    line="#257de0",
    faint_line="#b6d5f8",
    series=(
        *("#257de0", "#f47230", "#00b894", "#f2a600"),
        *("#ee7fac", "#008a17", "#6a4ce2", "#ec4647"),
    ),
)
DARK = Theme(
    surface="#191919",
    ink="#efefef",
    second_ink="#9c9c9c",
    grid="#303030",
    axis="#474747",
    line="#338ced",
    faint_line="#0e3d7e",
    series=(
        *("#338ced", "#e76624", "#00a888", "#d28e05"),
        *("#e24d8b", "#0aac23", "#9887ef", "#eb6263"),
    ),
)

Ramp = tuple[str, ...]

RISING: Ramp = ("#e9e4dd", "#f9c3a0", "#f47230", "#cf3f10", "#9c1f0a")
"""From nothing to all of it: one hue, light to dark. Its dark end still shows on a
dark window."""

BOTH_WAYS: Ramp = ("#0e3d7e", "#257de0", "#e6e6e6", "#ec4647", "#7d1516")
"""From one sign to the other, through a grey that means neither."""


def parts(colour: str) -> tuple[float, float, float]:
    """Return a colour's red, green and blue, each from 0 to 1."""
    found = QColor(colour)
    return found.redF(), found.greenF(), found.blueF()


def shades(ramp: Ramp, count: int = 256) -> npt.NDArray[np.float64]:
    """Return a ramp as `count` colours, each red, green and blue from 0 to 1."""
    stops = np.array([parts(colour) for colour in ramp])
    places = np.linspace(0, len(ramp) - 1, count)
    return np.stack(
        [np.interp(places, np.arange(len(ramp)), stops[:, i]) for i in range(3)], 1
    )
