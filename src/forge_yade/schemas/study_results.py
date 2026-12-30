# SPDX-License-Identifier: MIT
"""What `forge results --json` answers (docs/interfaces/commands.md, §4).

It holds what the results folder's tables hold (schemas/results.py), and which of
the study's runs aren't in them. The app shows a study's results from it, and
computes none itself (APP-1, APP-30).
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from forge_yade.schemas.base import (
    CatalogName,
    Integer,
    MetricName,
    Model,
    Sha256,
    StudyName,
    Text,
)
from forge_yade.schemas.plan import State

Format = Literal["study-results/1"]

FORMAT: Format = "study-results/1"
"""The version of the answers that this forge prints."""

Value = Annotated[float, Field(json_schema_extra={"unit": "the result's own unit"})]
"""A result's value, in the SI unit that the test's `test.toml` gives it."""

Values = Annotated[dict[MetricName, Value], Field(min_length=1)] | None
"""A value for each result of the test, by name."""

FOR_A_DEVIATION = 2
"""How many complete runs it takes to have a standard deviation."""


class RunResults(Model):
    """One run of the study: a variation's replicate."""

    replicate: Annotated[Integer, Field(ge=1)]
    """Its replicate's number, counted from 1."""

    run_id: Sha256
    """Its ID, which names its directory."""

    state: State
    """What it needs, as in the plan. Only those that are `done` have results."""

    values: Values = None
    """Its results. Absent unless it's done."""

    @model_validator(mode="after")
    def _results_once_done(self) -> Self:
        if (self.state == "done") != (self.values is not None):
            message = "a run has results if it's done, and only then"
            raise ValueError(message)
        return self


class VariationResults(Model):
    """A variation of the study, with the results of its runs."""

    name: Text
    """The variation's name (EXP-3)."""

    label: Text
    """What sets it apart from the others, for people (decision 0041)."""

    runs: Annotated[tuple[RunResults, ...], Field(min_length=1)]
    """Every run of it, by replicate, whether it's done or not."""

    mean: Values = None
    """The mean of each result over the runs that are done. Absent if none is."""

    std: Values = None
    """The sample standard deviation (n - 1) of each. Absent with fewer than two."""

    @model_validator(mode="after")
    def _what_the_runs_allow(self) -> Self:
        done = [run.values for run in self.runs if run.values is not None]
        if (self.mean is not None) != bool(done):
            message = "there's a mean once a run is done, and only then"
            raise ValueError(message)
        if (self.std is not None) != (len(done) >= FOR_A_DEVIATION):
            message = "there's a standard deviation once two runs are done"
            raise ValueError(message)
        named = {frozenset(found) for found in (*done, self.mean, self.std) if found}
        if len(named) > 1:
            message = "every run, mean and deviation has the same results"
            raise ValueError(message)
        return self


class ResultsAnswer(Model):
    """A study's results, by variation, and the runs that aren't in them."""

    format: Format
    """The answer's version."""

    study: StudyName
    """The study's name."""

    test: CatalogName
    """Its kind of test: the folder in `catalog/tests/` whose `test.toml` says
    what each result is, and in which unit."""

    results_id: Sha256 | None = None
    """The results' ID: they're in `results/<study>/<results-id>/`. Absent if no
    run is done, since there are no results then."""

    variations: Annotated[tuple[VariationResults, ...], Field(min_length=1)]
    """Every variation, in the study's order."""

    @model_validator(mode="after")
    def _an_id_once_there_are_results(self) -> Self:
        if (self.results_id is not None) != any(one.mean for one in self.variations):
            message = "results have an ID once a run is done, and only then"
            raise ValueError(message)
        return self
