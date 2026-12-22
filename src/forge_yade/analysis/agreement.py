# SPDX-License-Identifier: MIT
"""Whether two sets of a study's results agree (REPRO-6, decision 0021).

A key metric agrees when the 90% confidence interval of its relative
difference between the sets, averaged over the variations, lies within its
margin on both sides: an equivalence test, which too few runs fail.

Replicate k uses the same seeds in every variation (REPRO-3), so its values
rise and fall together across variations, and don't count as separate
evidence. Each replicate is therefore averaged over the variations first,
each value relative to its variation's original mean. The replicates, which
are independent, are then compared by Welch's t-interval, which lets the two
sets scatter differently. Replicate k isn't paired with the other set's: on
another architecture, the same seeds gave unrelated results.

The image has no SciPy, so Student's t is computed here, from the regularized
incomplete beta function.
"""

from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence

CONFIDENCE = 0.90
"""The confidence of the interval that must lie within the margin (REPRO-6)."""

POWER = 0.80
"""How often sets that truly agree should pass, when counting the replicates
they need (REPRO-6)."""

FEWEST = 2
"""The fewest replicates that have a scatter."""

Values = dict[str, dict[int, float]]
"""A metric's values in one set of results: by variation, then replicate."""


@dataclass(frozen=True)
class Interval:
    """A relative difference between two sets, with its confidence interval."""

    difference: float
    """The difference of the means, relative to the original's."""

    low: float
    """The interval's lower end."""

    high: float
    """Its upper end."""

    def within(self, margin: float) -> bool:
        """Return whether the whole interval lies within the margin."""
        return -margin < self.low and self.high < margin

    def outside(self, margin: float) -> bool:
        """Return whether the whole interval lies beyond the margin."""
        return self.low >= margin or self.high <= -margin


@dataclass(frozen=True)
class Agreement:
    """How a metric compares between two sets of results."""

    overall: Interval
    """The difference averaged over the variations: what is tested."""

    variations: dict[str, Interval]
    """Each variation's own difference: reported, not tested."""

    scatter: float
    """The two sets' pooled standard deviation between replicates, each
    averaged over the variations, relative to the original's mean."""


def compare(new: Values, original: Values) -> Agreement:
    """Compare a metric's values with the original ones, by variation.

    Both sets have the same variations. Only the replicates that a set has in
    all of them count, and there must be at least `FEWEST` in each set.
    """
    means = {
        name: statistics.fmean(whole(original)[name].values()) for name in original
    }
    ours, theirs = _averaged(whole(new), means), _averaged(whole(original), means)
    return Agreement(
        overall=_interval(ours, theirs),
        variations={
            name: _interval(
                _relative(whole(new)[name], means[name]),
                _relative(whole(original)[name], means[name]),
            )
            for name in original
        },
        scatter=math.sqrt(
            (statistics.variance(ours) + statistics.variance(theirs)) / 2
        ),
    )


def whole(values: Values) -> Values:
    """Return the values of the replicates that every variation has."""
    shared = set.intersection(*(set(found) for found in values.values()))
    return {
        name: {k: found[k] for k in sorted(shared)} for name, found in values.items()
    }


def scatter(values: Values) -> float | None:
    """Return the relative scatter between replicates, averaged over variations.

    None with fewer than `FEWEST` replicates that every variation has.
    """
    found = whole(values)
    if len(next(iter(found.values()))) < FEWEST:
        return None
    means = {name: statistics.fmean(v.values()) for name, v in found.items()}
    return statistics.stdev(_averaged(found, means))


def replicates_needed(relative_scatter: float, margin: float) -> int:
    """Return about how many replicates each set needs, if the sets truly agree.

    With them, the test passes in `POWER` of cases. The formula takes the
    scatter as known, so for a few replicates it's a little low.
    """
    normal = statistics.NormalDist()
    z = normal.inv_cdf((1 + CONFIDENCE) / 2) + normal.inv_cdf((1 + POWER) / 2)
    return max(FEWEST, math.ceil(2 * (z * relative_scatter / margin) ** 2))


def _relative(values: Mapping[int, float], mean: float) -> list[float]:
    return [value / mean for value in values.values()]


def _averaged(values: Values, means: Mapping[str, float]) -> list[float]:
    """Return each replicate's value relative to the means, over the variations."""
    relative = [_relative(found, means[name]) for name, found in values.items()]
    return [statistics.fmean(replicate) for replicate in zip(*relative, strict=True)]


def _interval(new: Sequence[float], original: Sequence[float]) -> Interval:
    """Return the interval of two independent sets' difference, by Welch's method.

    Both are relative to the original's mean, which is 1. Dividing by that
    mean, itself uncertain, scales its share of the error by the ratio.
    """
    mean = statistics.fmean(new)
    a = statistics.variance(new) / len(new)
    b = statistics.variance(original) / len(original) * mean**2
    difference = mean - statistics.fmean(original)
    if a + b == 0:
        return Interval(difference, difference, difference)
    freedom = (a + b) ** 2 / (a**2 / (len(new) - 1) + b**2 / (len(original) - 1))
    half = t_quantile((1 + CONFIDENCE) / 2, freedom) * math.sqrt(a + b)
    return Interval(difference, difference - half, difference + half)


def t_quantile(probability: float, freedom: float) -> float:
    """Return Student's t's quantile, for a probability of at least one half."""
    low, high = 0.0, 1.0
    while t_probability(high, freedom) < probability:
        low, high = high, 2 * high
    while low < (middle := (low + high) / 2) < high:  # until no double lies between
        if t_probability(middle, freedom) < probability:
            low = middle
        else:
            high = middle
    return middle


def t_probability(t: float, freedom: float) -> float:
    """Return the probability that Student's t is below `t`, for `t` of 0 or more."""
    return 1 - _beta(freedom / (freedom + t * t), freedom / 2, 0.5) / 2


def _beta(x: float, a: float, b: float) -> float:
    """Return the regularized incomplete beta function, by its continued fraction."""
    if x <= 0 or x >= 1:
        return min(max(x, 0.0), 1.0)
    if x > (a + 1) / (a + b + 2):  # where the fraction converges slowly
        return 1 - _beta(1 - x, b, a)
    front = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log1p(-x)
    )
    # Lentz's method. The terms alternate between two forms.
    tiny = 1e-300
    c, d = 1.0, 1 / (1 - (a + b) * x / (a + 1) or tiny)
    result = d
    for m in range(1, 1000):
        even = m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m))
        odd = -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))
        for term in (even, odd):
            d = 1 / (1 + term * d or tiny)
            c = 1 + term / c or tiny
            result *= c * d
        if abs(c * d - 1) < 1e-15:  # noqa: PLR2004 - a double's precision
            break
    return front * result / a
