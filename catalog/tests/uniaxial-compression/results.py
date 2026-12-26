# SPDX-License-Identifier: MIT
"""Uniaxial compression's results, and which of its settings clash.

Simulated and lab curves both go through `results` (CAL-2). The curve has the
signs that `series.csv` records, negative in compression (decision 0011), and
the results are positive magnitudes (decision 0013).
"""

from __future__ import annotations

import statistics
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

MODULUS_LOW = 0.15
"""The lowest stress the modulus is fitted over, as a fraction of the peak.

EN 12390-13 fits its chord from a stress between 10 % and 15 % of the
strength. The top of that range keeps the fit clear of the seating seen in
decision 0011's spike, which reached about 9 % of the peak. The project
lead's choice, on 2026-12-21.
"""

MODULUS_HIGH = 1 / 3
"""The highest stress the modulus is fitted over, as a fraction of the peak:
EN 12390-13's upper stress, a third of the strength."""

_POINTS = 3
"""The fewest rows, at different strains, the modulus is fitted through.

A line passes through any two rows, whatever the curve does between them, so
two can't show that the curve is straight there. The project lead's choice,
on 2026-12-24. The runs stored by then that reach a real peak have 10 or more.
"""


def results(
    curve: Mapping[str, Sequence[float]],
    _settings: Mapping[str, Any],
    _specimen: Mapping[str, Any],
) -> dict[str, float]:
    """Return the test's results, computed from its curve alone.

    - `peak_stress`: the largest compressive stress.
    - `strain_at_peak`: the compressive strain where the curve first
      reaches it, seating included (decision 0011).
    - `elastic_modulus`: the least-squares slope of stress against strain
      over the rows before the peak whose stress lies between
      `MODULUS_LOW` and `MODULUS_HIGH` times the peak.
    """
    axial_strain, axial_stress = curve["axial_strain"], curve["axial_stress"]
    if len(axial_strain) != len(axial_stress):
        message = "the curve's strain and stress have different numbers of rows"
        raise ValueError(message)
    strain = [-value for value in axial_strain]
    stress = [-value for value in axial_stress]
    if not stress or max(stress) <= 0:
        message = "the curve has no compressive stress"
        raise ValueError(message)
    peak = max(stress)
    at = stress.index(peak)
    low, high = MODULUS_LOW * peak, MODULUS_HIGH * peak
    fitted = [row for row in range(at) if low <= stress[row] <= high]
    if len({strain[row] for row in fitted}) < _POINTS:
        message = (
            f"{len(fitted)} row(s) before the peak have a stress between"
            f" {MODULUS_LOW:g} and {MODULUS_HIGH:.3g} times the peak's: fitting"
            f" the modulus needs {_POINTS} at different strains"
        )
        raise ValueError(message)
    fit = statistics.linear_regression(
        [strain[row] for row in fitted], [stress[row] for row in fitted]
    )
    return {
        "peak_stress": peak,
        "strain_at_peak": strain[at],
        "elastic_modulus": fit.slope,
    }


def problems(settings: Mapping[str, Any]) -> list[str]:
    """Return what's wrong between settings: one that could never apply."""
    if settings["seating_strain"] <= settings["stop_strain"]:
        # `stop_after_peak` would never apply (decision 0016).
        return ["the test would reach stop_strain before seating_strain"]
    return []
