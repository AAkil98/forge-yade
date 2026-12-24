# SPDX-License-Identifier: MIT
"""Unit tests of the metrics, src/forge_yade/analysis/metrics.py.

They compute metrics from made-up curves whose answers are known, given
with the signs `series.csv` records, negative in compression.
"""

from __future__ import annotations

import pytest

from forge_yade.analysis.metrics import (
    COMPUTE,
    CURVES,
    MODULUS_HIGH,
    MODULUS_LOW,
    MetricError,
    uniaxial_compression,
)
from forge_yade.schemas.results import METRICS
from forge_yade.schemas.run_directory import SERIES

MODULUS = 2.0e9
"""The made-up curves' rising slope, in Pa."""

STEP = 1e-5
"""The strain between two rows of the made-up curves."""


def compressed(strains: list[float], stresses: list[float]) -> dict[str, float]:
    """Return the metrics of a curve given in positive magnitudes."""
    return uniaxial_compression([-e for e in strains], [-s for s in stresses])


# A short line: strain to 1e-3 and stress to 1 MPa, in 20 rows, as YADE
# records them. Three of its rows, or four, lie in the fitted band: one is at
# its lower bound, give or take a rounding error.
LINE = ([-1e-3 * row / 20 for row in range(21)], [-1e6 * row / 20 for row in range(21)])
LINE_PEAK_STRAIN = 1e-3


def rising(start: float, stop: float) -> list[float]:
    """Return strains from `start` to `stop`, one row per STEP."""
    count = round((stop - start) / STEP)
    return [start + STEP * row for row in range(count + 1)]


@pytest.mark.req("CAL-2", "DATA-7")
def test_a_rise_then_softening_gives_its_peak_and_slope() -> None:
    """The softening branch crosses the fitted band, but isn't fitted."""
    up = rising(0.0, 0.004)
    down = rising(0.004 + STEP, 0.006)
    strains = up + down
    stresses = [MODULUS * e for e in up] + [8e6 - 3e9 * (e - 0.004) for e in down]
    assert min(stresses[len(up) :]) < MODULUS_HIGH * 8e6
    found = compressed(strains, stresses)
    assert found["peak_stress"] == pytest.approx(8e6, rel=1e-12)
    assert found["strain_at_peak"] == pytest.approx(0.004, rel=1e-12)
    assert found["elastic_modulus"] == pytest.approx(MODULUS, rel=1e-9)


@pytest.mark.req("CAL-2", "DATA-7")
def test_seating_leaves_the_modulus_alone() -> None:
    """A toe reaching a tenth of the peak lies below the fitted band (decision 0011)."""
    toe, linear = rising(0.0, 0.002), rising(0.002 + STEP, 0.006)
    peak = 8e6 / 0.9
    seated = 0.1 * peak
    stresses = [seated * (e / 0.002) ** 2 for e in toe]
    stresses += [seated + MODULUS * (e - 0.002) for e in linear]
    found = compressed(toe + linear, stresses)
    assert found["peak_stress"] == pytest.approx(peak, rel=1e-12)
    assert found["strain_at_peak"] == pytest.approx(0.006, rel=1e-12)
    assert found["elastic_modulus"] == pytest.approx(MODULUS, rel=1e-9)


@pytest.mark.req("CAL-2", "DATA-7")
def test_the_fit_uses_the_rows_between_its_bounds() -> None:
    """Between 15 % and a third of the peak, both included, and before the peak.

    The rows in the band lie on a line of slope 1; any other row would
    change the slope: below the band, above it, or after the peak.
    """
    peak = 9.0
    low, high = MODULUS_LOW * peak, MODULUS_HIGH * peak
    rows = [
        (0.0, 0.0),
        (1.0, 1.0),
        (low + 0.65, low),
        (3.0, 2.35),
        (high + 0.65, high),
        (4.5, 5.0),
        (5.0, peak),
        (6.0, 2.0),
    ]
    found = compressed([e for e, _ in rows], [s for _, s in rows])
    assert found["elastic_modulus"] == pytest.approx(1.0, rel=1e-12)


@pytest.mark.req("DATA-7")
def test_the_peaks_strain_is_where_the_curve_first_reaches_it() -> None:
    """On a plateau, its start."""
    strains = [*LINE[0], -1.1e-3, -1.2e-3]
    stresses = [*LINE[1], -1e6, -0.9e6]
    found = uniaxial_compression(strains, stresses)
    assert found["strain_at_peak"] == LINE_PEAK_STRAIN


@pytest.mark.req("DATA-7")
def test_metrics_are_positive_magnitudes() -> None:
    """Though the curve is negative in compression (decision 0013)."""
    assert uniaxial_compression(*LINE) == {
        "peak_stress": 1e6,
        "strain_at_peak": LINE_PEAK_STRAIN,
        "elastic_modulus": pytest.approx(1e9, rel=1e-12),
    }


@pytest.mark.req("DATA-7")
@pytest.mark.parametrize(
    ("strains", "stresses", "message"),
    [
        ([], [], "no compressive stress"),
        ([0.0, 1e-3], [0.0, 0.0], "no compressive stress"),
        ([0.0, 1e-3], [0.0, -1e6], "no compressive stress"),
        ([0.0, 1e-3], [0.0, 1e6], "0 row"),
        ([0.0, 1e-3, 2e-3], [0.0, 2e5, 1e6], "1 row"),
        ([0.0, 1e-3, 2e-3, 5e-3], [0.0, 2e5, 3e5, 1e6], "2 row.*needs 3 at"),
        ([0.0, 1e-3, 2e-3, 2e-3, 5e-3], [0.0, 2e5, 3e5, 3.1e5, 1e6], "3 row"),
        ([0.0, 1e-3], [0.0], "different numbers of rows"),
    ],
    ids=[
        "empty",
        "no stress",
        "tension only",
        "straight to the peak",
        "one row in the band",
        "two rows in the band",
        "three rows at two strains",
        "columns of different lengths",
    ],
)
def test_a_curve_without_its_metrics_is_refused(
    strains: list[float], stresses: list[float], message: str
) -> None:
    """Rather than given a modulus fitted through fewer than three strains."""
    with pytest.raises(MetricError, match=message):
        compressed(strains, stresses)


@pytest.mark.req("DATA-5", "CAL-2")
def test_each_loading_type_has_one_function_for_its_metrics() -> None:
    """It returns the metrics the results schema names, from series columns."""
    assert COMPUTE.keys() == METRICS.keys() == CURVES.keys()
    for loading, compute in COMPUTE.items():
        series = {column.name for column in SERIES[loading]}
        assert set(CURVES[loading]) <= series
        found = compute(*LINE)
        assert list(found) == [metric.name for metric in METRICS[loading]]
