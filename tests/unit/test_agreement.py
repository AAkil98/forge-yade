# SPDX-License-Identifier: MIT
"""Unit tests of the equivalence test, src/forge_yade/analysis/agreement.py.

They check it on made-up replicates with known answers, and its promises
by drawing many made-up studies: how often sets that differ pass, and how
often sets that agree do (REPRO-6). The draws are seeded, so they repeat.
"""

from __future__ import annotations

import random
import statistics

import pytest

from forge_yade.analysis.agreement import (
    Values,
    compare,
    replicates_needed,
    scatter,
    t_probability,
    t_quantile,
    whole,
)

MARGIN = 0.02
SCATTER = 0.03
"""The made-up replicates' relative scatter, as in the spec's example."""
PAIRS = 1000
"""Pairs of made-up studies drawn to count how often they pass."""
CHANCE = 3 * (0.05 * 0.95 / PAIRS) ** 0.5
"""How far a true rate of 5% may be from its count, by chance: 3 deviations."""


def drawn(
    source: random.Random,
    replicates: int,
    *,
    shift: float = 0.0,
    variations: int = 1,
    shared: float = 1.0,
) -> Values:
    """Draw a study's values: `shared` is how much of the scatter variations share."""
    values: Values = {f"v{v}": {} for v in range(variations)}
    for k in range(1, replicates + 1):
        common = source.gauss()
        for v in range(variations):
            own = shared**0.5 * common + (1 - shared) ** 0.5 * source.gauss()
            mean = 5.0e6 * (v + 1)
            values[f"v{v}"][k] = mean * (1 + shift) * (1 + SCATTER * own)
    return values


# Student's t, against published tables.


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize(
    ("probability", "freedom", "quantile"),
    [
        (0.95, 1, 6.314),
        (0.95, 2, 2.920),
        (0.95, 5, 2.015),
        (0.95, 10, 1.812),
        (0.95, 30, 1.697),
        (0.95, 120, 1.658),
        (0.95, 1e6, 1.645),
        (0.975, 4, 2.776),
        (0.975, 18, 2.101),
        (0.995, 9, 3.250),
    ],
)
def test_students_t_matches_the_published_tables(
    probability: float, freedom: float, quantile: float
) -> None:
    """To the three decimals they give."""
    assert t_quantile(probability, freedom) == pytest.approx(quantile, abs=6e-4)


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize("t", [0.0, 0.1, 1.0, 3.0, 40.0])
def test_students_t_matches_its_closed_forms(t: float) -> None:
    """For 2 degrees of freedom, on both sides of the fraction's switch."""
    assert t_probability(t, 2) == pytest.approx(0.5 + t / (2 * (2 + t * t) ** 0.5))


# The test itself.


@pytest.mark.req("REPRO-6")
def test_a_known_case_gives_welchs_interval() -> None:
    """Worked by hand: 3 and 3 replicates, with equal scatter of 1%."""
    original: Values = {"base": {1: 99.0, 2: 100.0, 3: 101.0}}
    new: Values = {"base": {1: 100.0, 2: 101.0, 3: 102.0}}
    found = compare(new, original).overall
    assert found.difference == pytest.approx(0.01)
    # 2.132 is t's 95% quantile at 4 degrees; the ratio adds 1% to one term.
    half = 2.132 * (1e-4 / 3 * (1 + 1.01**2)) ** 0.5
    assert found.high - found.difference == pytest.approx(half, rel=1e-3)
    assert found.difference - found.low == pytest.approx(half, rel=1e-3)


@pytest.mark.req("REPRO-6")
def test_the_interval_says_agreement_difference_or_neither() -> None:
    """Too few runs give an interval that is neither within nor beyond."""
    source = random.Random(1)  # noqa: S311 - made-up data, not a secret
    original = drawn(source, 200)
    same = compare(drawn(source, 200), original).overall
    assert same.within(MARGIN)
    other = compare(drawn(source, 200, shift=0.05), original).overall
    assert other.outside(MARGIN)
    few = compare(drawn(source, 4), whole_of(original, 4)).overall
    assert not few.within(MARGIN)
    assert not few.outside(MARGIN)


def whole_of(values: Values, replicates: int) -> Values:
    """Return the first replicates of each variation."""
    return {
        name: {k: v for k, v in found.items() if k <= replicates}
        for name, found in values.items()
    }


def passing(
    replicates: int, *, shift: float, variations: int = 1, shared: float = 1.0
) -> float:
    """Return how often made-up sets at 3% scatter pass, out of `PAIRS`."""
    source = random.Random(20261222)  # noqa: S311 - made-up data, not a secret
    drawn_pairs = (
        (
            drawn(
                source,
                replicates,
                shift=shift,
                variations=variations,
                shared=shared,
            ),
            drawn(source, replicates, variations=variations, shared=shared),
        )
        for _ in range(PAIRS)
    )
    return statistics.fmean(
        compare(new, original).overall.within(MARGIN) for new, original in drawn_pairs
    )


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize(
    ("replicates", "variations", "shared"),
    [(40, 1, 1.0), (14, 3, 1.0), (40, 3, 0.5), (150, 1, 1.0)],
)
def test_sets_that_differ_by_the_margin_pass_at_most_5_percent_of_the_time(
    replicates: int, variations: int, shared: float
) -> None:
    """Also when variations share their scatter, as those of one packing do."""
    rate = passing(replicates, shift=MARGIN, variations=variations, shared=shared)
    assert rate <= 0.05 + CHANCE


@pytest.mark.req("REPRO-6")
def test_the_replicates_needed_let_sets_that_agree_pass() -> None:
    """At 3% scatter and a 2% margin, about 40 pass four times in five."""
    needed = replicates_needed(SCATTER, MARGIN)
    assert needed == pytest.approx(40, abs=2)
    assert passing(needed, shift=0.0) == pytest.approx(0.80, abs=0.04)


@pytest.mark.req("REPRO-6")
def test_sets_that_scatter_differently_are_pooled() -> None:
    """The replicates needed depend on both sets' variances alike."""
    original: Values = {"base": {1: 99.0, 2: 100.0, 3: 101.0}}  # 1%
    new: Values = {"base": {1: 97.0, 2: 100.0, 3: 103.0}}  # 3%
    pooled = ((0.01**2 + 0.03**2) / 2) ** 0.5
    assert compare(new, original).scatter == pytest.approx(pooled)
    assert compare(original, new).scatter == pytest.approx(pooled)


# Several variations.


@pytest.mark.req("REPRO-6", "REPRO-3")
def test_variations_that_scatter_together_count_once() -> None:
    """Three variations of the same packings scatter as one does."""
    source = random.Random(2)  # noqa: S311 - made-up data, not a secret
    together = scatter(drawn(source, 400, variations=3))
    apart = scatter(drawn(source, 400, variations=3, shared=0.0))
    assert together == pytest.approx(SCATTER, rel=0.1)
    assert apart == pytest.approx(SCATTER / 3**0.5, rel=0.1)


@pytest.mark.req("REPRO-6")
def test_each_variation_has_its_own_difference() -> None:
    """One may be far off while the average isn't."""
    source = random.Random(3)  # noqa: S311 - made-up data, not a secret
    original = drawn(source, 100, variations=2)
    new = drawn(source, 100, variations=2)
    new["v0"] = {k: v * 1.05 for k, v in new["v0"].items()}
    new["v1"] = {k: v * 0.95 for k, v in new["v1"].items()}
    found = compare(new, original)
    assert found.overall.within(MARGIN)
    assert found.variations["v0"].outside(MARGIN)
    assert found.variations["v1"].outside(MARGIN)


@pytest.mark.req("REPRO-6")
def test_only_replicates_that_every_variation_has_count() -> None:
    """A failed run takes its replicate out of the comparison."""
    values: Values = {"a": {1: 1.0, 2: 2.0, 3: 3.0}, "b": {1: 1.0, 3: 3.0, 4: 4.0}}
    assert whole(values) == {"a": {1: 1.0, 3: 3.0}, "b": {1: 1.0, 3: 3.0}}
    assert scatter({"a": {1: 1.0, 2: 2.0}, "b": {1: 1.0}}) is None


@pytest.mark.req("REPRO-6")
def test_identical_sets_agree_exactly() -> None:
    """Even without scatter, where Welch's formula divides by zero."""
    values: Values = {"base": {1: 5.0, 2: 5.0}}
    found = compare(values, values).overall
    assert (found.low, found.difference, found.high) == (0, 0, 0)
