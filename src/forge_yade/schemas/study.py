# SPDX-License-Identifier: MIT
"""The study config: `studies/<study>/study.toml` (EXP-3).

A study names its question, seed, replicates and key metrics, a base
configuration made of catalog names, numerical settings and overrides, and
the variations to run: all combinations of its sweep axes, or a list.
Other studies' outputs (EXP-4), lab data (DATA-10) and the calibration
fields (§8) come with the code that uses them.
"""

from __future__ import annotations

from typing import Annotated, Self

from pydantic import Field, JsonValue, model_validator

from forge_yade.schemas.base import (
    Byte,
    CatalogName,
    Dimensionless,
    DottedPath,
    Integer,
    MetricName,
    Model,
    Second,
    Text,
)

# Overrides and variations hold values of any parameter, so the parameter's
# own schema checks them once the study is resolved (EXP-5).
type Overrides = dict[DottedPath, JsonValue]


class KeyMetric(Model):
    """A key metric whose margin isn't the default 2% (REPRO-6)."""

    name: MetricName
    """The metric."""

    margin: Annotated[Dimensionless, Field(gt=0, lt=1)]
    """The margin, relative to the original value."""

    reason: Text
    """Why this margin and not the default."""


class ComputingNeeds(Model):
    """What the study is expected to need, stated before it runs (ENV-7)."""

    core_time: Annotated[Second, Field(gt=0)]
    """Core time of all its runs together."""

    memory_per_run: Annotated[Byte, Field(gt=0)]
    """Peak memory of one run."""

    disk: Annotated[Byte, Field(gt=0)]
    """Disk space of its packings, runs and results together."""


class StudySettings(Model):
    """The study's question and how it's answered: the `[study]` table."""

    question: Text
    """The question the study answers."""

    seed: Annotated[Integer, Field(ge=0)]
    """The seed every other seed derives from (REPRO-3)."""

    replicates: Annotated[Integer, Field(ge=1)]
    """Runs per variation, differing only in their seeds."""

    key_metrics: Annotated[list[MetricName | KeyMetric], Field(min_length=1)]
    """The metrics the conclusions rest on, each with the default margin of
    2%, or as a table with its own margin and the reason (REPRO-6)."""

    computing: ComputingNeeds
    """The expected computing needs (ENV-7)."""

    @model_validator(mode="after")
    def _distinct_key_metrics(self) -> Self:
        names = [m if isinstance(m, str) else m.name for m in self.key_metrics]
        if len(set(names)) < len(names):
            message = "each key metric is listed once"
            raise ValueError(message)
        return self


class Numerics(Model):
    """Numerical settings: a run's (§2.1), or a packing's compaction's."""

    time_step_factor: Annotated[Dimensionless, Field(gt=0, le=1)]
    """The time step, as a fraction of YADE's estimate of the critical time
    step (`PWaveTimeStep`)."""

    damping: Annotated[Dimensionless, Field(ge=0, lt=1)]
    """Numerical damping of YADE's integrator (`NewtonIntegrator.damping`)."""

    threads: Annotated[Integer, Field(ge=1)] = 1
    """Threads: one unless the size requires more (REPRO-5)."""


class Base(Model):
    """The base configuration every variation starts from: `[base]`."""

    specimen: CatalogName
    """The specimen, by catalog name."""

    protocol: CatalogName
    """The test protocol, by catalog name."""

    numerics: Numerics
    """The numerical settings."""

    overrides: Overrides = Field(default_factory=dict)
    """Values that replace the catalog's, by dotted path (ARCH-5)."""


class StudyConfig(Model):
    """A study config: `studies/<study>/study.toml` (EXP-3)."""

    study: StudySettings
    """The question, seed, replicates, key metrics and computing needs."""

    base: Base
    """The base configuration."""

    sweep: dict[DottedPath, Annotated[list[JsonValue], Field(min_length=1)]] = Field(
        default_factory=dict
    )
    """Sweep axes, by dotted path: every combination of their values is a
    variation."""

    variations: Annotated[list[Overrides], Field(min_length=1)] | None = None
    """The variations, listed instead of swept: each sets values by dotted
    path."""

    @model_validator(mode="after")
    def _sweep_or_list(self) -> Self:
        if self.sweep and self.variations is not None:
            message = "a study sweeps axes or lists its variations, not both (EXP-3)"
            raise ValueError(message)
        return self
