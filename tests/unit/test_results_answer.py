# SPDX-License-Identifier: MIT
"""Unit tests of what `forge results --json` answers, schemas/study_results.py.

The examples in tests/examples/study-results/ are what it printed on 2026-12-29 for a
real study cut down to a few runs: with all of them done, with some left out, and once
forge's code had changed. Their labels came on 2026-12-30, from the code that makes
them; what forge printed then was the same. The app's tests read the same files.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest
from pydantic import ValidationError

from forge_yade.schemas.study_results import FORMAT, ResultsAnswer

if TYPE_CHECKING:
    from collections.abc import Callable

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "study-results"


@pytest.mark.req("APP-30", "ARCH-10", "ARCH-11")
@pytest.mark.parametrize(
    ("name", "states", "scatter"),
    [
        ("complete", {"done"}, [True, True, True]),
        ("some-left-out", {"done", "failed", "new"}, [True, False, False]),
        ("stale", {"stale"}, [False, False, False]),
    ],
)
def test_the_examples_are_results(
    name: str, states: set[str], scatter: list[bool]
) -> None:
    """Which give the same text again: the examples are what forge prints."""
    text = (EXAMPLES / "1" / f"{name}.json").read_text("utf-8")
    answer = ResultsAnswer.model_validate_json(text)
    assert answer.model_dump_json(indent=2, exclude_none=True) + "\n" == text
    assert {run.state for one in answer.variations for run in one.runs} == states
    assert [one.std is not None for one in answer.variations] == scatter
    assert (answer.results_id is None) == (name == "stale")


@pytest.mark.req("ARCH-11")
def test_each_version_has_its_examples() -> None:
    """In a folder of its own."""
    found = {f"study-results/{path.name}" for path in EXAMPLES.iterdir()}
    assert found == {FORMAT}


def _drop_values(found: dict[str, Any]) -> None:
    del found["variations"][0]["runs"][0]["values"]


def _not_done(found: dict[str, Any]) -> None:
    found["variations"][0]["runs"][0]["state"] = "failed"


def _drop_mean(found: dict[str, Any]) -> None:
    del found["variations"][0]["mean"]


def _one_run(found: dict[str, Any]) -> None:
    del found["variations"][0]["runs"][1:]


def _other_results(found: dict[str, Any]) -> None:
    found["variations"][0]["std"] = {"another": 1.0}


@pytest.mark.req("APP-30", "ARCH-11")
@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda found: found.update(format="study-results/2"), "study-results/1"),
        (lambda found: found.update(more=1), "more"),
        (lambda found: found.pop("results_id"), "results have an ID"),
        (_drop_values, "a run has results"),
        (_not_done, "a run has results"),
        (_drop_mean, "there's a mean"),
        (_one_run, "there's a standard deviation"),
        (_other_results, "the same results"),
    ],
)
def test_what_isnt_a_studys_results_is_refused(
    change: Callable[[dict[str, Any]], object], says: str
) -> None:
    """Another version, or results that don't go with the runs."""
    found = json.loads((EXAMPLES / "1" / "complete.json").read_text("utf-8"))
    change(found)
    with pytest.raises(ValidationError, match=says):
        ResultsAnswer.model_validate_json(json.dumps(found))
