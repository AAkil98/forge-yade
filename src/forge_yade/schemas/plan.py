# SPDX-License-Identifier: MIT
"""What `forge plan --json` answers (docs/interfaces/commands.md, §3).

The app reads it to say what a study will launch, and how long that should
take, before anything starts (APP-14, APP-30).
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field

from forge_yade.schemas.base import Integer, Model, Second, Sha256, StudyName, Text
from forge_yade.schemas.run_directory import PackingInputs, RunInputs

Format = Literal["plan/1"]

FORMAT: Format = "plan/1"
"""The version of the plans that this forge prints."""

State = Literal["new", "done", "stale", "failed"]
"""What a planned packing or run needs (EXP-7)."""

ExpectedTime = Annotated[Second, Field(ge=0)] | None


class PackingAnswer(Model):
    """A packing that the study's runs start from."""

    packing_id: Sha256
    """Its ID, which names its directory."""

    state: State
    """What it needs."""

    expected_time: ExpectedTime = None
    """How long it should take on this machine: the mean of the study's packings
    that were made on one like it. Absent if none was."""

    inputs: PackingInputs
    """Its inputs, as the launcher will write them (EXP-5)."""


class RunAnswer(Model):
    """One run of the study: a variation's replicate."""

    variation: Text
    """Its variation's name."""

    variation_label: Text
    """What sets its variation apart from the others, for people (decision 0041)."""

    replicate: Annotated[Integer, Field(ge=1)]
    """Its replicate's number, counted from 1."""

    run_id: Sha256
    """Its ID, which names its directory."""

    packing_id: Sha256
    """The packing that it starts from."""

    state: State
    """What it needs."""

    expected_time: ExpectedTime = None
    """How long it should take on this machine: the mean of its variation's runs
    that finished on one like it, or else of the study's. Absent if none did."""

    inputs: RunInputs
    """Its inputs, as the launcher will write them (EXP-5)."""


class PlanAnswer(Model):
    """A study's packings and runs, and what each needs."""

    format: Format
    """The answer's version."""

    study: StudyName
    """The study's name."""

    core_time: Annotated[Second, Field(gt=0)]
    """Core time of all its runs together, as the study's file expects (ENV-7)."""

    packings: tuple[PackingAnswer, ...]
    """Its packings, in the order that its runs first use them."""

    runs: tuple[RunAnswer, ...]
    """Its runs, by variation, then by replicate."""
