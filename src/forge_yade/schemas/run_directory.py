# SPDX-License-Identifier: MIT
"""The files of run and packing directories (docs/interfaces/run-directory.md).

Every JSON file names the directory's format version (decision 0008).
Readers refuse a version they don't know, and forge keeps reading every
earlier one (ARCH-11). Version 1 is a draft until the first real run is
written to a data store, so the simulation code may still change it: the
series' final columns come with the protocol code.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import AwareDatetime, Field, model_validator

from forge_yade.schemas.base import (
    Array,
    Byte,
    CatalogName,
    Column,
    Digest,
    Integer,
    Model,
    Second,
    Sha256,
    Text,
    read_versioned,
)
from forge_yade.schemas.catalog import (
    CpmValues,
    Literature,
    PackingRecipe,
    UniaxialCompression,
)
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.study import Numerics

if TYPE_CHECKING:
    from pathlib import Path

Format = Literal["run-directory/1"]

FORMAT: Format = "run-directory/1"
"""The format version this forge writes."""

INPUTS_FILE = "inputs.json"
"""A run or packing directory's resolved inputs (decision 0008)."""

PACKING_FILE = "packing.npz"
"""A packing directory's output: its arrays are `PACKING_ARRAYS`."""

SERIES_FILE = "series.csv"
"""A run's measurements over time: its columns are `SERIES`'s."""

OUTCOME_FILE = "outcome.json"
"""How the simulation says it ended: written last, by YADE (decision 0012)."""

PROVENANCE_FILE = "provenance.json"
"""Written last, by the launcher: its presence means complete (run-directory.md §4)."""

FAILURE_FILE = "failure.json"
"""Present only if the last attempt failed (run-directory.md §5)."""

READS = (FORMAT,)
"""Every format version this forge reads (ARCH-11)."""

SEED_LIMIT = 2**31
"""Seeds are below this, since YADE's `makeCloud` takes its seed as a C `int`."""

Commit = Annotated[str, Field(pattern=r"^([0-9a-f]{40}|[0-9a-f]{64})$")]
"""A git commit's full hash."""

_SEGMENT = r"[A-Za-z0-9_-][A-Za-z0-9._-]*"
RelativePath = Annotated[str, Field(pattern=rf"^{_SEGMENT}(/{_SEGMENT})*$")]
"""A path inside the directory: no leading `/`, and no `..` or hidden files."""


def _check_id(given: str, identity: Model) -> None:
    """Refuse an ID that isn't its identity's: the file was changed after."""
    if given != identity_id(identity):
        message = "the ID doesn't match the identity, so the file was changed"
        raise ValueError(message)


# Inputs: EXP-5, EXP-6 and EXP-8, as decision 0008 shapes them.


class PackingIdentity(Model):
    """What a packing's ID is the hash of (EXP-8)."""

    recipe: PackingRecipe
    """The recipe, as resolved."""

    seed: Annotated[Integer, Field(ge=0, lt=SEED_LIMIT)]
    """The packing's seed, derived from the study's (REPRO-3)."""

    environment_id: Digest
    """The environment the packing is generated in (ENV-9)."""

    fingerprint: Sha256
    """The fingerprint of the packing code (EXP-8)."""


class PackingDescription(Model):
    """What a packing records but doesn't hash (decision 0008)."""

    recipe: CatalogName
    """The recipe's catalog name."""


class PackingInputs(Model):
    """A packing directory's `inputs.json`."""

    format: Format
    """The directory's format version (decision 0008)."""

    packing_id: Sha256
    """The SHA-256 of the identity's canonical JSON (DATA-6)."""

    identity: PackingIdentity
    """Everything that can change the packing."""

    description: PackingDescription
    """Names, recorded but not hashed."""

    @model_validator(mode="after")
    def _id_matches(self) -> Self:
        _check_id(self.packing_id, self.identity)
        return self


class RunIdentity(Model):
    """What a run's ID is the hash of: all that can change its outputs (EXP-6)."""

    material: CpmValues
    """The material's values (ARCH-3)."""

    protocol: UniaxialCompression
    """The test protocol."""

    numerics: Numerics
    """The numerical settings."""

    packing_id: Sha256
    """The packing the run starts from, by ID (ARCH-2)."""

    environment_id: Digest
    """The environment the run executes in (ENV-9)."""

    fingerprint: Sha256
    """The fingerprint of the simulation code the run uses (EXP-6)."""


class Execution(Model):
    """How a run is carried out: recorded, not hashed (EXP-6).

    Empty for now: the checkpoint interval comes with checkpoints (EXP-12),
    and the resources a job requests with clusters (EXP-9).
    """


class RunDescription(Model):
    """What a run records but doesn't hash (decision 0008)."""

    specimen: CatalogName
    """The specimen's catalog name."""

    packing: CatalogName
    """The packing recipe's catalog name."""

    material: CatalogName
    """The material's catalog name."""

    protocol: CatalogName
    """The test protocol's catalog name."""

    origin: Literature
    """Where the material's values come from (PAPER-5)."""


class RunInputs(Model):
    """A run directory's `inputs.json`: what YADE reads (ARCH-2)."""

    format: Format
    """The directory's format version (decision 0008)."""

    run_id: Sha256
    """The SHA-256 of the identity's canonical JSON (EXP-6, DATA-6)."""

    identity: RunIdentity
    """Everything that can change the outputs."""

    execution: Execution
    """How the run is carried out."""

    description: RunDescription
    """Names and sources, recorded but not hashed."""

    @model_validator(mode="after")
    def _id_matches(self) -> Self:
        _check_id(self.run_id, self.identity)
        return self


# Provenance, outcomes, failures and claims: REPRO-7, EXP-11, run-directory.md.


class Code(Model):
    """The code a run or packing ran (REPRO-7)."""

    commit: Commit
    """The commit of the repo's checkout."""

    uncommitted: bool
    """Whether the checkout had uncommitted changes (REPRO-9)."""


class Machine(Model):
    """The machine a run or packing ran on, as its container saw it (REPRO-7)."""

    architecture: Literal["amd64", "arm64"]
    """The CPU architecture (ENV-3)."""

    cpu: Text
    """The CPU's model."""

    cpus: Annotated[Integer, Field(ge=1)]
    """Logical CPUs the container could use."""

    memory: Annotated[Byte, Field(gt=0)]
    """Memory the container could use."""

    os: Text
    """The operating system's kernel and release, as `uname` gives them."""


class Timing(Model):
    """When a packing was generated, and how it ended (REPRO-7)."""

    started: AwareDatetime
    """When it started."""

    ended: AwareDatetime
    """When it ended."""

    duration: Annotated[Second, Field(ge=0)]
    """Wall-clock time from start to end."""

    exit_status: Integer
    """YADE's exit status."""


class RunTiming(Timing):
    """When a run ran, how far, and how it ended (REPRO-7)."""

    steps: Annotated[Integer, Field(ge=0)]
    """Steps run."""


class PackingRead(Model):
    """The packing a run read, by ID and checksum (ARCH-2)."""

    packing_id: Sha256
    """The packing's ID."""

    sha256: Sha256
    """The checksum of its `packing.npz`, as read."""


Outputs = Annotated[dict[RelativePath, Sha256], Field(min_length=1)]


class PackingProvenance(Model):
    """A packing directory's `provenance.json`: its presence means complete."""

    format: Format
    """The directory's format version (decision 0008)."""

    packing_id: Sha256
    """The packing's ID."""

    inputs: PackingInputs
    """The packing's inputs, so the record stands alone (PAPER-10)."""

    code: Code
    """The code that generated it."""

    yade_version: Text
    """The YADE version that generated it."""

    machine: Machine
    """The machine it was generated on."""

    timing: Timing
    """When it was generated."""

    outputs: Outputs
    """The checksum of each output, by path."""

    @model_validator(mode="after")
    def _same_packing(self) -> Self:
        if self.packing_id != self.inputs.packing_id:
            message = "packing_id isn't the inputs' packing ID"
            raise ValueError(message)
        return self


class RunProvenance(Model):
    """A run directory's `provenance.json`: its presence means complete (REPRO-7)."""

    format: Format
    """The directory's format version (decision 0008)."""

    run_id: Sha256
    """The run's ID."""

    inputs: RunInputs
    """The run's inputs, so the record stands alone (PAPER-10)."""

    code: Code
    """The code that ran."""

    yade_version: Text
    """The YADE version that ran it."""

    machine: Machine
    """The machine it ran on."""

    timing: RunTiming
    """When it ran, how far, and how it ended."""

    packing: PackingRead
    """The packing it read, by ID and checksum."""

    outputs: Outputs
    """The checksum of each output, by path (REPRO-4)."""

    attempts: Annotated[Integer, Field(ge=0)]
    """Failed attempts before this one, kept in `attempts/`."""

    resumed: bool
    """Whether the run resumed from a checkpoint (EXP-12)."""

    @model_validator(mode="after")
    def _same_run(self) -> Self:
        if self.run_id != self.inputs.run_id:
            message = "run_id isn't the inputs' run ID"
            raise ValueError(message)
        if self.packing.packing_id != self.inputs.identity.packing_id:
            message = "the packing read isn't the one the inputs name"
            raise ValueError(message)
        return self


FailureReason = Literal["step-limit", "non-finite", "error"]
"""Why a run or packing failed (EXP-11)."""


class Failure(Model):
    """`failure.json`: why the last attempt of a run or packing failed (EXP-11)."""

    format: Format
    """The directory's format version (decision 0008)."""

    reason: FailureReason
    """The step limit was reached, values became NaN or infinite, or an error
    stopped it."""

    message: Text
    """What happened, for people."""

    step: Annotated[Integer, Field(ge=0)] | None = None
    """The step it failed at, if it got as far as stepping."""

    started: AwareDatetime
    """When the attempt started."""

    ended: AwareDatetime
    """When it failed."""

    code: Code
    """The code that ran."""

    yade_version: Text
    """The YADE version that ran it."""

    machine: Machine
    """The machine it ran on."""


class Stopped(Model):
    """Why a simulation stopped without its outputs: a `FailedError` (EXP-11)."""

    reason: FailureReason
    """The step limit was reached, values became NaN or infinite, or an error
    stopped it."""

    message: Text
    """What happened, for people."""

    step: Annotated[Integer, Field(ge=0)] | None = None
    """The step it stopped at, if it got as far as stepping."""


class Outcome(Model):
    """`outcome.json`: how the simulation ended, as it says (decision 0012).

    YADE's entry writes it last. The launcher reads it to write
    `provenance.json` or `failure.json`. It isn't an output (REPRO-4).
    """

    format: Format
    """The directory's format version (decision 0008)."""

    yade_version: Text
    """The YADE version that ran (YADE: `yade.config.version`)."""

    steps: Annotated[Integer, Field(ge=0)]
    """Steps run, until the simulation ended or stopped."""

    failure: Stopped | None = None
    """Why it stopped without its outputs; absent if it ran to its end."""


class Claim(Model):
    """`.claim/owner.json`: who holds a run or packing (run-directory.md §3)."""

    format: Format
    """The directory's format version (decision 0008)."""

    host: Text
    """The host name of the launcher's machine."""

    pid: Annotated[Integer, Field(ge=1)]
    """The launcher's process ID."""

    slurm_job: Annotated[Integer, Field(ge=1)] | None = None
    """The SLURM job, on a cluster."""

    slurm_array_task: Annotated[Integer, Field(ge=0)] | None = None
    """The SLURM array task, on a cluster."""

    claimed: AwareDatetime
    """When the launcher claimed it."""


# The arrays and columns of the outputs, as DATA-5 asks.

PACKING_ARRAYS: tuple[Array, ...] = (
    Array(
        name="centers",
        dtype="float64",
        shape="(n, 3)",
        unit="m",
        meaning="Each sphere's centre: x, y and z, with the box's lower corner"
        " at the origin.",
    ),
    Array(
        name="radii",
        dtype="float64",
        shape="(n,)",
        unit="m",
        meaning="Each sphere's radius, in the order of `centers`.",
    ),
)
"""The arrays of a packing directory's `packing.npz`, which holds no others
(decision 0009)."""

SERIES: dict[str, tuple[Column, ...]] = {
    "uniaxial-compression": (
        Column(name="step", unit="1", meaning="The step the row was recorded at."),
        Column(name="time", unit="s", meaning="Simulated time."),
        Column(
            name="axial_strain",
            unit="1",
            meaning=(
                "Strain along z: the change in the platens' gap over their"
                " initial gap, negative in compression (decision 0011)."
            ),
        ),
        Column(
            name="axial_stress",
            unit="Pa",
            meaning=(
                "Nominal stress along z: the mean force of the spheres on the"
                " two platens over the specimen's initial cross-section,"
                " negative in compression (decision 0011)."
            ),
        ),
    ),
}
"""The columns of `series.csv`, by the protocol's loading type."""


def read[T: Model](path: Path, schema: type[T]) -> T:
    """Read a JSON file of a run or packing directory (ARCH-11).

    A format version this forge doesn't read is refused first, with the file
    and the version named, before anything else is checked (`FormatError`).
    """
    return read_versioned(path, schema, READS)
