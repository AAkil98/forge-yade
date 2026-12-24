# SPDX-License-Identifier: MIT
"""Metrics: numbers computed from a test's curve (CAL-2, decision 0013).

Each loading type has one function, which simulated and lab curves both go
through (CAL-2). It takes the curve's columns with the signs `series.csv`
records them with, negative in compression (decision 0011), and returns the
loading type's metrics, named as `schemas.results.METRICS` names them, with
compressive quantities as positive magnitudes (decision 0013).

Changing how a metric is computed changes the analysis code's fingerprint,
so results computed before get a new ID rather than being misread.
"""

from __future__ import annotations

import statistics
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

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


class MetricError(Exception):
    """A curve a metric can't be computed from; the message says why."""


def uniaxial_compression(
    axial_strain: Sequence[float], axial_stress: Sequence[float]
) -> dict[str, float]:
    """Return a uniaxial compression test's metrics.

    - `peak_stress`: the largest compressive stress.
    - `strain_at_peak`: the compressive strain where the curve first
      reaches it, seating included (decision 0011).
    - `elastic_modulus`: the least-squares slope of stress against strain
      over the rows before the peak whose stress lies between
      `MODULUS_LOW` and `MODULUS_HIGH` times the peak.
    """
    if len(axial_strain) != len(axial_stress):
        message = "the curve's strain and stress have different numbers of rows"
        raise MetricError(message)
    strain = [-value for value in axial_strain]
    stress = [-value for value in axial_stress]
    if not stress or max(stress) <= 0:
        message = "the curve has no compressive stress"
        raise MetricError(message)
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
        raise MetricError(message)
    fit = statistics.linear_regression(
        [strain[row] for row in fitted], [stress[row] for row in fitted]
    )
    return {
        "peak_stress": peak,
        "strain_at_peak": strain[at],
        "elastic_modulus": fit.slope,
    }


CURVES: dict[str, tuple[str, ...]] = {
    "uniaxial-compression": ("axial_strain", "axial_stress"),
}
"""The columns of `series.csv` each loading type's metrics are computed from."""

COMPUTE: dict[str, Callable[..., dict[str, float]]] = {
    "uniaxial-compression": uniaxial_compression,
}
"""The function that computes each loading type's metrics."""
