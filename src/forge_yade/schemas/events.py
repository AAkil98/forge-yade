# SPDX-License-Identifier: MIT
"""What `forge run --json` says while it runs (docs/interfaces/commands.md, §2).

One event a line, each a JSON document of its own that names the format's
version. The app reads them to show what's done and what's left (APP-30).
"""

from __future__ import annotations

from typing import Annotated, Literal, Self

from pydantic import Field, TypeAdapter, model_validator

from forge_yade.schemas.base import Integer, Model, Sha256, StudyName, Text
from forge_yade.schemas.run_directory import Stopped

Format = Literal["run-events/1"]

FORMAT: Format = "run-events/1"
"""The version of the events that this forge prints."""

Kind = Literal["packing", "run"]
"""What can be launched."""

State = Literal["complete", "failed", "done", "held", "waiting", "interrupted"]
"""How a launch ended.

`done`: another launcher completed it meanwhile; `held`: another launcher
holds it; `waiting`: a run whose packing isn't complete, so it didn't
start; `interrupted`: stopped before it ended, with nothing recorded.
"""


class ChosenRun(Model):
    """A run that will be launched."""

    run_id: Sha256
    """Its ID, which names its directory."""

    packing_id: Sha256
    """The packing that it starts from."""

    variation: Text
    """Its variation's name."""

    replicate: Annotated[Integer, Field(ge=1)]
    """Its replicate's number, counted from 1."""


class Planned(Model):
    """The first event: what will be launched, in this order."""

    format: Format
    """The events' version."""

    event: Literal["planned"]
    """Which event this is."""

    study: StudyName
    """The study's name."""

    packings: tuple[Sha256, ...]
    """The IDs of the packings to make, which comes first."""

    runs: tuple[ChosenRun, ...]
    """The runs to carry out."""


class Started(Model):
    """YADE is about to start on a packing or run, which is claimed by now."""

    format: Format
    """The events' version."""

    event: Literal["started"]
    """Which event this is."""

    kind: Kind
    """What it is."""

    id: Sha256
    """Its packing or run ID, which names its directory."""


class Ended(Model):
    """A packing or run has ended, or won't start."""

    format: Format
    """The events' version."""

    event: Literal["ended"]
    """Which event this is."""

    kind: Kind
    """What it is."""

    id: Sha256
    """Its packing or run ID, which names its directory."""

    state: State
    """How it ended."""

    failure: Stopped | None = None
    """Why it failed; absent unless it did."""

    @model_validator(mode="after")
    def _only_a_failure_says_why(self) -> Self:
        if (self.failure is not None) != (self.state == "failed"):
            message = "a failed launch says why, and no other does"
            raise ValueError(message)
        return self


Event = Planned | Started | Ended

EVENT: TypeAdapter[Event] = TypeAdapter(Annotated[Event, Field(discriminator="event")])
"""Reads a line."""
