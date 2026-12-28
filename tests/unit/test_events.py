# SPDX-License-Identifier: MIT
"""Unit tests of the events of `forge run --json`, src/forge_yade/schemas/events.py.

The examples in tests/examples/run-events/ are what two real studies printed on
2026-12-28: one with runs that reach their step limit, and one that was stopped.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from forge_yade.schemas.events import EVENT, FORMAT, Ended, Planned

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-events"
ID = "a" * 64
ENDED = {"format": FORMAT, "event": "ended", "kind": "run", "id": ID}
FAILURE = {"reason": "error", "message": "YADE exited with 3"}


@pytest.mark.req("APP-30", "ARCH-10", "ARCH-11")
@pytest.mark.parametrize(
    ("name", "states"),
    [("some-fail", {"complete", "failed"}), ("stopped", {"interrupted"})],
)
def test_every_line_of_the_examples_is_an_event(name: str, states: set[str]) -> None:
    """Which gives the same line again: the examples are what forge prints."""
    lines = (EXAMPLES / "1" / f"{name}.jsonl").read_text("utf-8").splitlines()
    events = [EVENT.validate_json(line) for line in lines]
    assert [event.model_dump_json(exclude_none=True) for event in events] == lines
    assert [isinstance(event, Planned) for event in events[:2]] == [True, False]
    assert {e.state for e in events if isinstance(e, Ended)} == states


@pytest.mark.req("ARCH-11")
def test_each_version_has_its_examples() -> None:
    """In a folder of its own."""
    versions = {f"run-events/{path.name}" for path in EXAMPLES.iterdir()}
    assert versions == {FORMAT}


@pytest.mark.req("APP-30", "ARCH-11")
@pytest.mark.parametrize(
    ("event", "says"),
    [
        (ENDED | {"state": "failed"}, "a failed launch says why"),
        (ENDED | {"state": "complete", "failure": FAILURE}, "no other does"),
        (ENDED | {"state": "lost"}, "state"),
        (ENDED | {"state": "complete", "format": "run-events/2"}, "run-events/1"),
        (ENDED | {"state": "complete", "event": "paused"}, "paused"),
        (ENDED | {"state": "complete", "more": 1}, "more"),
    ],
)
def test_what_isnt_an_event_is_refused(event: dict[str, object], says: str) -> None:
    """Another version too."""
    with pytest.raises(ValidationError, match=says):
        EVENT.validate_json(json.dumps(event))
