# SPDX-License-Identifier: MIT
"""Numbers as people read them: their unit, and three significant digits."""

from __future__ import annotations

import math

UNITS: dict[str, dict[str, float]] = {
    "1": {"%": 0.01},
    "m": {"mm": 1e-3},
    "s": {"ms": 1e-3},
    "1/s": {},
    "N": {"kN": 1e3},
    "Pa": {"kPa": 1e3, "MPa": 1e6, "GPa": 1e9},
    "rad": {"deg": math.pi / 180},
}
"""Each SI unit's other units, with what one of them is worth. It's forge's own
table, `schemas/plugins.py`, which a test of forge's compares it with. It goes
once `forge list` gives each value's unit and worth (the interface's spec, §4.1).
"""

DIGITS = 3


def worth(unit: str, shown: str) -> float:
    """Return what one `shown` is worth in the SI unit `unit`."""
    return 1.0 if shown == unit else UNITS[unit][shown]


def written(value: float, unit: str = "1") -> str:
    """Return a number with three significant digits, and its unit if it has one."""
    text = f"{value:,.{_decimals(value)}f}" if math.isfinite(value) else "none"
    return text if unit == "1" else f"{text} {unit}"


def scattered(mean: float, deviation: float | None) -> str:
    """Return a mean with its standard deviation, to the same decimal.

    The mean has three significant digits, or more if the deviation needs them to
    show at all. One specimen has no deviation, which is said.
    """
    if deviation is None:
        return f"{written(mean)}, no scatter"
    decimals = _decimals(mean)
    if deviation:
        decimals = max(decimals, -_size(deviation))
    return f"{mean:,.{decimals}f} ± {deviation:,.{decimals}f}"


def _decimals(value: float) -> int:
    """Return how many decimals give a number three significant digits."""
    return max(0, DIGITS - 1 - _size(value))


def _size(value: float) -> int:
    """Return the power of ten of a number's first digit."""
    return math.floor(math.log10(abs(value))) if value else 0
