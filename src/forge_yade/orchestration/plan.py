# SPDX-License-Identifier: MIT
"""Planning: a study turned into its packings and runs (EXP-3 to EXP-8).

A study runs each variation once per replicate. Replicate k of every
variation uses the same seeds (REPRO-3), so variations with the same
packing recipe share replicate k's packing (EXP-8). For each packing and
run, planning builds the inputs the launcher will write, in the current
environment and with the current code's fingerprints (EXP-5, EXP-6), and
reads its state from the data store. Planning writes nothing
(run-directory.md §4).

A planned packing or run is:

- `done` when its directory is complete;
- `failed` when its last attempt failed (EXP-11);
- `stale` when it has no directory, but the store holds a complete one made
  from the same inputs with other simulation code (EXP-7). A run's packing
  counts by its recipe, seed and environment rather than its ID, since a
  change to the packing code changes the ID too. Failed directories don't
  count: one that failed with older code leaves the run new;
- `new` otherwise, including while a launcher holds it or after one
  stopped: telling those apart takes a write (run-directory.md §3).
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from statistics import fmean
from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from forge_yade.provenance.fingerprint import (
    PACKAGE,
    packing_fingerprint,
    run_fingerprint,
)
from forge_yade.schemas.base import Digest
from forge_yade.schemas.catalog import CpmValues
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.run_directory import (
    FORMAT,
    SEED_LIMIT,
    Execution,
    PackingDescription,
    PackingIdentity,
    PackingInputs,
    RunDescription,
    RunIdentity,
    RunInputs,
)
from forge_yade.store.directories import (
    complete_packings,
    complete_runs,
    packing_state,
    run_state,
)

if TYPE_CHECKING:
    from pathlib import Path

    from pydantic import JsonValue

    from forge_yade.config.study import Study, Variation
    from forge_yade.schemas.plan import State
    from forge_yade.schemas.plugins import KindOfTest
    from forge_yade.schemas.run_directory import Machine
    from forge_yade.store.directories import State as Found

STATES: tuple[State, ...] = ("done", "stale", "failed", "new")
"""Every state, in the order reports list them."""

_DIGEST = TypeAdapter(Digest)


class PlanError(Exception):
    """A study that can't be planned; the message says why."""


@dataclass(frozen=True)
class PlannedPacking:
    """A packing that a study's runs start from (EXP-8)."""

    inputs: PackingInputs
    """Its inputs, as the launcher will write them."""

    state: State
    """What it needs."""

    expected_time: float | None = None
    """How long it should take, in s, if finished ones say (`with_times`)."""


@dataclass(frozen=True)
class PlannedRun:
    """One run of a study: a variation's replicate (EXP-3)."""

    variation: str
    """The variation's name."""

    replicate: int
    """The replicate's number, counted from 1."""

    inputs: RunInputs
    """Its inputs, as the launcher will write them."""

    kind: KindOfTest
    """Its kind of test, whose `loading.py` carries it out."""

    state: State
    """What it needs."""

    expected_time: float | None = None
    """How long it should take, in s, if finished ones say (`with_times`)."""


@dataclass(frozen=True)
class Plan:
    """A study's packings and runs, with what each needs."""

    study: str
    """The study's name."""

    packings: list[PlannedPacking]
    """Its packings, in the order its runs first use them."""

    runs: list[PlannedRun]
    """Its runs, by variation, then by replicate."""


def seed(study_seed: int, replicate: int, purpose: str) -> int:
    """Return the seed of one replicate, for one purpose, from the study's (REPRO-3).

    It's the SHA-256 of the three as canonical JSON, reduced below
    `SEED_LIMIT`. The variation isn't part of it, so replicate k uses the
    same seeds in every variation. `purpose` says what the seed is for, such
    as `packing`, so seeds added later change none of the earlier ones.
    Changing how seeds are derived changes every run ID, so it needs a
    decision record (ARCH-11).
    """
    parts = {"purpose": purpose, "replicate": replicate, "study_seed": study_seed}
    text = json.dumps(parts, sort_keys=True, separators=(",", ":"))
    return int.from_bytes(hashlib.sha256(text.encode()).digest()) % SEED_LIMIT


def make_plan(
    study: Study, store: Path, environment_id: str, package: Path = PACKAGE
) -> Plan:
    """Plan a study's packings and runs, and read what each needs from the store.

    `store` is a folder already checked to be a data store (DATA-15), and
    `package` the package whose simulation code is fingerprinted.
    """
    packings, runs = defined_runs(study, environment_id, package)
    packing_keys, run_keys = _stored_keys(store)
    kinds = {variation.name: variation.kind for variation in study.variations}
    return Plan(
        study=study.name,
        packings=[
            PlannedPacking(
                inputs=inputs,
                state=_state(
                    packing_state(store, packing_id),
                    stale=_packing_key(inputs.identity) in packing_keys,
                ),
            )
            for packing_id, inputs in packings.items()
        ],
        runs=[
            PlannedRun(
                variation=name,
                replicate=replicate,
                inputs=inputs,
                kind=kinds[name],
                state=_state(
                    run_state(store, inputs.run_id),
                    stale=_run_key(
                        inputs.identity, packings[inputs.identity.packing_id].identity
                    )
                    in run_keys,
                ),
            )
            for name, replicate, inputs in runs
        ],
    )


def with_times(plan: Plan, store: Path, machine: Machine) -> Plan:
    """Return a plan that says how long each packing and run should take.

    It's how long the study's own finished ones took, on machines with this
    one's CPU, whatever code made them: the mean of the same variation's runs,
    or else of all the study's; and of its packings. Without any it stays None.
    """
    packings = {r.packing_id: r for r in complete_packings(store)}
    planned = {p.inputs.packing_id: p.inputs.identity for p in plan.packings}
    variations = {
        _run_key(r.inputs.identity, planned[r.inputs.identity.packing_id]): r.variation
        for r in plan.runs
    }
    wanted = {_packing_key(identity) for identity in planned.values()}
    of_packings = [
        made.timing.duration
        for made in packings.values()
        if _alike(made.machine, machine)
        and _packing_key(made.inputs.identity) in wanted
    ]
    of_runs: dict[str, list[float]] = {name: [] for name in variations.values()}
    for run in complete_runs(store):
        packing = packings.get(run.inputs.identity.packing_id)
        if packing is not None and _alike(run.machine, machine):
            name = variations.get(
                _run_key(run.inputs.identity, packing.inputs.identity)
            )
            if name is not None:
                of_runs[name].append(run.timing.duration)
    of_study = [duration for durations in of_runs.values() for duration in durations]
    return replace(
        plan,
        packings=[replace(p, expected_time=_mean(of_packings)) for p in plan.packings],
        runs=[
            replace(r, expected_time=_mean(of_runs[r.variation] or of_study))
            for r in plan.runs
        ],
    )


def _alike(one: Machine, other: Machine) -> bool:
    """Return whether two machines have the same CPU."""
    return (one.architecture, one.cpu) == (other.architecture, other.cpu)


def _mean(durations: list[float]) -> float | None:
    """Return the mean, or None of nothing."""
    return fmean(durations) if durations else None


def defined_runs(
    study: Study, environment_id: str, package: Path = PACKAGE
) -> tuple[dict[str, PackingInputs], list[tuple[str, int, RunInputs]]]:
    """Return a study's packings, by ID, and runs, without reading a data store.

    Each run comes with its variation's name and its replicate's number.
    """
    try:
        _DIGEST.validate_python(environment_id, strict=True)
    except ValidationError as error:
        message = f"the environment ID isn't an image digest: {environment_id!r}"
        raise PlanError(message) from error
    packing_code = packing_fingerprint(package)
    settings = study.config.study
    packings: dict[str, PackingInputs] = {}
    runs: list[tuple[str, int, RunInputs]] = []
    defined: dict[str, str] = {}
    for variation in study.variations:
        run_code = run_fingerprint(
            variation.material.contact_model, variation.kind, package
        )
        for replicate in range(1, settings.replicates + 1):
            packing_seed = seed(settings.seed, replicate, "packing")
            packing = _packing(variation, packing_seed, environment_id, packing_code)
            packings.setdefault(packing.packing_id, packing)
            run = _run(variation, packing.packing_id, environment_id, run_code)
            this = f"variation {variation.name!r}, replicate {replicate}"
            if run.run_id in defined:
                message = (
                    f"{defined[run.run_id]} and {this} are the same run,"
                    " so the study would count it twice (EXP-3)"
                )
                raise PlanError(message)
            defined[run.run_id] = this
            runs.append((variation.name, replicate, run))
    return packings, runs


def _packing(
    variation: Variation, packing_seed: int, environment_id: str, fingerprint: str
) -> PackingInputs:
    """Return the inputs of a variation's packing with this seed (EXP-8)."""
    identity = PackingIdentity(
        recipe=variation.packing,
        seed=packing_seed,
        environment_id=environment_id,
        fingerprint=fingerprint,
    )
    return PackingInputs(
        format=FORMAT,
        packing_id=identity_id(identity),
        identity=identity,
        description=PackingDescription(recipe=variation.names.packing),
    )


def _run(
    variation: Variation, packing_id: str, environment_id: str, fingerprint: str
) -> RunInputs:
    """Return the inputs of a variation's run from this packing (EXP-5, EXP-6)."""
    material = variation.material
    # A Material is a CpmValues, and would keep its origin in the identity:
    # where values come from is described, not hashed (decision 0008).
    values = CpmValues.model_validate(material.model_dump(exclude={"origin"}))
    identity = RunIdentity(
        material=values,
        protocol=variation.protocol,
        numerics=variation.numerics,
        packing_id=packing_id,
        environment_id=environment_id,
        fingerprint=fingerprint,
    )
    names = variation.names
    return RunInputs(
        format=FORMAT,
        run_id=identity_id(identity),
        identity=identity,
        execution=Execution(),
        description=RunDescription(
            specimen=names.specimen,
            packing=names.packing,
            material=names.material,
            protocol=names.protocol,
            origin=material.origin,
        ),
    )


def _stored_keys(store: Path) -> tuple[set[str], set[str]]:
    """Return the keys of the store's complete packings, then of its runs.

    A run is keyed only if its packing is in the store too, since its key
    needs the packing's inputs.
    """
    packings = {r.packing_id: r.inputs.identity for r in complete_packings(store)}
    runs = set()
    for record in complete_runs(store):
        identity = record.inputs.identity
        packing = packings.get(identity.packing_id)
        if packing is not None:
            runs.add(_run_key(identity, packing))
    return {_packing_key(identity) for identity in packings.values()}, runs


def _packing_key(identity: PackingIdentity) -> str:
    """Return a key for a packing's inputs, whatever code made it (EXP-7)."""
    return _hash(_without_code(identity.model_dump(mode="json", exclude_none=True)))


def _run_key(identity: RunIdentity, packing: PackingIdentity) -> str:
    """Return a key for a run's inputs, whatever code made it or its packing."""
    data = _without_code(identity.model_dump(mode="json", exclude_none=True))
    data["packing_id"] = _packing_key(packing)
    return _hash(data)


def _without_code(data: dict[str, JsonValue]) -> dict[str, JsonValue]:
    return {key: value for key, value in data.items() if key != "fingerprint"}


def _hash(data: dict[str, JsonValue]) -> str:
    text = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return hashlib.sha256(text.encode()).hexdigest()


def _state(found: Found, *, stale: bool) -> State:
    """Return what a planned packing or run needs, from its directory's state."""
    if found == "complete":
        return "done"
    if found == "failed":
        return "failed"
    if found == "absent" and stale:
        return "stale"
    return "new"
