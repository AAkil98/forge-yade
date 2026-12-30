# SPDX-License-Identifier: MIT
"""Unit tests of what `forge plan --json` answers, src/forge_yade/schemas/plan.py.

The examples in tests/examples/plan/ are what it printed on 2026-12-28 for a real
study cut down to a few runs: before any had finished, once two had failed, and
once forge's code had changed. Their labels came on 2026-12-30, from the code that
makes them. The app's tests read the same files.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_yade.schemas.plan import FORMAT, PlanAnswer

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "plan"


@pytest.mark.req("APP-30", "ARCH-10", "ARCH-11")
@pytest.mark.parametrize(
    ("name", "states", "timed"),
    [
        ("new", {"new"}, False),
        ("some-failed", {"done", "failed"}, True),
        ("stale", {"stale"}, True),
    ],
)
def test_the_examples_are_plans(name: str, states: set[str], *, timed: bool) -> None:
    """Which give the same text again: the examples are what forge prints."""
    text = (EXAMPLES / "1" / f"{name}.json").read_text("utf-8")
    answer = PlanAnswer.model_validate_json(text)
    assert answer.model_dump_json(indent=2, exclude_none=True) + "\n" == text
    assert {run.state for run in answer.runs} == states
    assert {run.expected_time is not None for run in answer.runs} == {timed}


@pytest.mark.req("ARCH-11")
def test_each_version_has_its_examples() -> None:
    """In a folder of its own."""
    assert {f"plan/{path.name}" for path in EXAMPLES.iterdir()} == {FORMAT}


@pytest.mark.req("APP-30", "ARCH-11")
@pytest.mark.parametrize(
    ("change", "says"),
    [
        ({"format": "plan/2"}, "plan/1"),
        ({"core_time": 0}, "core_time"),
        ({"more": 1}, "more"),
    ],
)
def test_what_isnt_a_plan_is_refused(change: dict[str, Any], says: str) -> None:
    """Another version too."""
    found = json.loads((EXAMPLES / "1" / "new.json").read_text("utf-8"))
    with pytest.raises(ValidationError, match=says):
        PlanAnswer.model_validate_json(json.dumps(found | change))
