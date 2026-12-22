# SPDX-License-Identifier: MIT
"""Unit tests of the run and packing directories' files, and of IDs.

They cover src/forge_yade/schemas/run_directory.py and ids.py, and read the
examples in tests/examples/run-directory/, one folder per format version that
forge reads (ARCH-11). The examples' values are made up.
"""

from __future__ import annotations

import copy
import csv
import json
import tomllib
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_yade.schemas.base import FormatError, Model
from forge_yade.schemas.ids import canonical_json, identity_id
from forge_yade.schemas.run_directory import (
    PACKING_ARRAYS,
    READS,
    SERIES,
    Claim,
    Failure,
    Outcome,
    PackingInputs,
    PackingProvenance,
    RunIdentity,
    RunInputs,
    RunProvenance,
    read,
)

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory"
V1 = EXAMPLES / "1"

# Every file of a run or packing directory, with its schema.
FILES: list[tuple[str, type[Model]]] = [
    ("packing/inputs.json", PackingInputs),
    ("packing/provenance.json", PackingProvenance),
    ("complete-run/inputs.json", RunInputs),
    ("complete-run/provenance.json", RunProvenance),
    ("failed-run/failure.json", Failure),
    ("complete-run/outcome.json", Outcome),
    ("failed-run/outcome.json", Outcome),
    ("packing/outcome.json", Outcome),
    ("claimed-run/.claim/owner.json", Claim),
]
RUN_INPUTS = "complete-run/inputs.json"
RUN_PROVENANCE = "complete-run/provenance.json"

# Passed as a value to `changed`, removes the key.
DELETE = object()


def load(name: str) -> dict[str, Any]:
    """Return a version-1 example's contents."""
    data: dict[str, Any] = json.loads((V1 / name).read_text(encoding="utf-8"))
    return data


def changed(data: dict[str, Any], dotted: str, value: object) -> dict[str, Any]:
    """Return a copy of the data, with one value set by its dotted path."""
    data = copy.deepcopy(data)
    *parents, last = dotted.split(".")
    table = data
    for key in parents:
        table = table[key]
    if value is DELETE:
        del table[last]
    else:
        table[last] = value
    return data


def written(tmp_path: Path, data: object) -> Path:
    """Write data as a JSON file, and return its path."""
    path = tmp_path / "file.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def validate[T: Model](schema: type[T], data: dict[str, Any]) -> T:
    """Validate data as a file's JSON, the way `read` does.

    Not `model_validate`: in strict mode it refuses timestamps given as
    strings, so a negative test could pass on that error instead of the one
    it means to cause. Negative tests also check that exactly one error
    occurred, for the same reason.
    """
    return schema.model_validate_json(json.dumps(data))


def identity() -> dict[str, Any]:
    """Return the example run's identity."""
    found: dict[str, Any] = load(RUN_INPUTS)["identity"]
    return found


def run_id(data: dict[str, Any]) -> str:
    """Return the ID of a run identity, given as data."""
    return identity_id(validate(RunIdentity, data))


# Reading: ARCH-10, ARCH-11.


@pytest.mark.req("ARCH-10", "ARCH-11")
@pytest.mark.parametrize(("name", "schema"), FILES, ids=[name for name, _ in FILES])
def test_every_example_reads(name: str, schema: type[Model]) -> None:
    """Consumers read what the format says producers write."""
    assert isinstance(read(V1 / name, schema), schema)


@pytest.mark.req("ARCH-11")
def test_every_version_forge_reads_has_its_examples() -> None:
    """So no version forge still reads goes untried."""
    versions = {version.rsplit("/", 1)[1] for version in READS}
    assert {path.name for path in EXAMPLES.iterdir()} == versions


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize(
    "version", ["run-directory/2", "run-directory/0", "packing/1", DELETE]
)
def test_an_unknown_version_is_refused_with_the_file_and_version(
    tmp_path: Path, version: object
) -> None:
    """Before anything else in the file is checked."""
    path = written(tmp_path, changed(load(RUN_INPUTS), "format", version))
    with pytest.raises(FormatError) as refused:
        read(path, RunInputs)
    shown = repr(None if version is DELETE else version)
    assert str(refused.value).startswith(f"{path}: unknown format {shown}")


@pytest.mark.req("ARCH-11")
def test_a_file_that_isnt_json_is_refused_with_its_name(tmp_path: Path) -> None:
    """A half-written file, for example."""
    path = tmp_path / "inputs.json"
    path.write_text('{"format": "run-directory/1", ', encoding="utf-8")
    with pytest.raises(FormatError, match="not JSON") as refused:
        read(path, RunInputs)
    assert str(refused.value).startswith(str(path))


@pytest.mark.req("EXP-6", "ARCH-11")
@pytest.mark.parametrize(
    ("name", "schema", "dotted", "value"),
    [
        (RUN_INPUTS, RunInputs, "identity.material.young", 1.3e9),
        (RUN_INPUTS, RunInputs, "identity.numerics.threads", 2),
        (RUN_PROVENANCE, RunProvenance, "inputs.identity.protocol.max_steps", 10),
        ("packing/inputs.json", PackingInputs, "identity.seed", 1),
    ],
)
def test_an_identity_changed_after_its_id_was_computed_is_refused(
    tmp_path: Path, name: str, schema: type[Model], dotted: str, value: object
) -> None:
    """Run outputs and their records are never edited by hand."""
    path = written(tmp_path, changed(load(name), dotted, value))
    with pytest.raises(FormatError, match="doesn't match the identity"):
        read(path, schema)


# IDs: EXP-6, DATA-6.


@pytest.mark.req("EXP-6")
@pytest.mark.parametrize(
    ("dotted", "value"),
    [
        ("material.young", 1.3e9),
        ("protocol.max_steps", 10),
        ("numerics.threads", 2),
        ("packing_id", "0" * 64),
        ("environment_id", "sha256:" + "0" * 64),
        ("fingerprint", "0" * 64),
    ],
)
def test_the_run_id_changes_with_every_part_of_the_identity(
    dotted: str, value: object
) -> None:
    """Values, packing, environment and simulation code (EXP-6)."""
    assert run_id(changed(identity(), dotted, value)) != run_id(identity())


@pytest.mark.req("EXP-6")
@pytest.mark.parametrize(
    ("dotted", "value"),
    [
        ("description.material", "renamed"),
        ("description.origin.references", ["doi:10.0000/corrected"]),
    ],
)
def test_the_run_id_ignores_the_description(dotted: str, value: object) -> None:
    """Renaming an entry or correcting a source re-runs nothing (decision 0008)."""
    inputs = validate(RunInputs, changed(load(RUN_INPUTS), dotted, value))
    assert inputs.run_id == load(RUN_INPUTS)["run_id"]


def reordered(node: object) -> object:
    """Return data with the keys of every table in reverse order."""
    if isinstance(node, dict):
        return {key: reordered(node[key]) for key in reversed(node)}
    return node


@pytest.mark.req("DATA-6")
def test_an_id_doesnt_depend_on_key_order() -> None:
    """Configs and files may list keys in any order."""
    flipped = reordered(identity())
    assert isinstance(flipped, dict)
    assert list(flipped) != list(identity())
    assert run_id(flipped) == run_id(identity())


@pytest.mark.req("DATA-6")
@pytest.mark.parametrize(
    "written_as",
    ["1200000000", "1_200_000_000", "1.2e9", "12e8", "1200000000.0"],
)
def test_an_id_doesnt_depend_on_how_a_number_is_written(written_as: str) -> None:
    """As TOML writes it, an integer or a float: the same value, the same ID."""
    young = tomllib.loads(f"young = {written_as}")["young"]
    assert run_id(changed(identity(), "material.young", young)) == run_id(identity())


class MadeUp(Model):
    """A model for the tests of canonical JSON."""

    zeta: float
    alpha: str
    count: int
    note: str | None = None


class WithoutNote(Model):
    """The same model, before its optional field was added."""

    zeta: float
    alpha: str
    count: int


@pytest.mark.req("DATA-6")
def test_canonical_json_is_sorted_compact_utf8_with_shortest_numbers() -> None:
    """The bytes an ID is the hash of, exactly as DATA-6 chooses them."""
    made_up = MadeUp(zeta=0.1, alpha="é", count=3)
    assert canonical_json(made_up) == '{"alpha":"é","count":3,"zeta":0.1}'.encode()


@pytest.mark.req("DATA-6")
def test_an_optional_field_left_unset_changes_no_id() -> None:
    """So adding an optional field later changes no existing ID (decision 0008)."""
    before = WithoutNote(zeta=0.1, alpha="a", count=3)
    after = MadeUp(zeta=0.1, alpha="a", count=3)
    assert identity_id(after) == identity_id(before)
    assert identity_id(MadeUp(zeta=0.1, alpha="a", count=3, note="n")) != identity_id(
        before
    )


@pytest.mark.req("ARCH-11", "EXP-6")
def test_a_run_from_before_the_seating_strain_keeps_its_id() -> None:
    """The example has none; a run that sets it is another run (decision 0016)."""
    record = read(V1 / RUN_PROVENANCE, RunProvenance)
    assert "seating_strain" not in identity()["protocol"]
    assert record.inputs.identity.protocol.seating_strain is None
    assert identity_id(record.inputs.identity) == record.run_id
    seated = changed(identity(), "protocol.seating_strain", -1e-3)
    assert run_id(seated) != record.run_id


# Provenance and failures: REPRO-7, EXP-11.


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize(
    "dotted",
    [
        "run_id",
        "inputs",
        "code.commit",
        "code.uncommitted",
        "yade_version",
        "machine.architecture",
        "machine.cpu",
        "machine.cpus",
        "machine.memory",
        "machine.os",
        "timing.started",
        "timing.ended",
        "timing.duration",
        "timing.steps",
        "timing.exit_status",
        "packing",
        "outputs",
        "attempts",
        "resumed",
    ],
)
def test_a_run_provenance_record_holds_every_item(dotted: str) -> None:
    """Every item REPRO-7 lists, and those the run-directory contract adds."""
    with pytest.raises(ValidationError, match="Field required") as raised:
        validate(RunProvenance, changed(load(RUN_PROVENANCE), dotted, DELETE))
    assert raised.value.error_count() == 1


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize(
    ("dotted", "value"),
    [
        ("outputs", {}),
        ("outputs", {"../escape.csv": "0" * 64}),
        ("outputs", {"/forge/store/series.csv": "0" * 64}),
        ("outputs", {".hidden": "0" * 64}),
        ("outputs", {"series.csv": "not a checksum"}),
        ("run_id", "0" * 64),
        ("packing.packing_id", "0" * 64),
        ("timing.started", "2026-12-19T13:00:00"),
    ],
    ids=[
        "no outputs",
        "an output outside the directory",
        "an absolute output path",
        "a hidden output",
        "a bad checksum",
        "another run's ID",
        "another packing",
        "a time without its zone",
    ],
)
def test_a_run_provenance_record_is_consistent(dotted: str, value: object) -> None:
    """Outputs inside the directory, one run, one packing, times in UTC."""
    with pytest.raises(ValidationError) as raised:
        validate(RunProvenance, changed(load(RUN_PROVENANCE), dotted, value))
    assert raised.value.error_count() == 1


@pytest.mark.req("REPRO-7")
def test_a_packing_provenance_record_names_its_own_packing() -> None:
    """Its ID is its inputs' ID."""
    data = changed(load("packing/provenance.json"), "packing_id", "0" * 64)
    with pytest.raises(ValidationError, match="packing_id") as raised:
        validate(PackingProvenance, data)
    assert raised.value.error_count() == 1


@pytest.mark.req("EXP-11")
@pytest.mark.parametrize("reason", ["step-limit", "non-finite", "error"])
def test_a_failure_names_one_of_its_reasons(reason: str) -> None:
    """The step limit, values that became NaN or infinite, or an error."""
    validate(Failure, changed(load("failed-run/failure.json"), "reason", reason))


@pytest.mark.req("EXP-11")
def test_a_failure_with_another_reason_is_refused() -> None:
    """So every failure falls in one of EXP-11's cases."""
    data = changed(load("failed-run/failure.json"), "reason", "timeout")
    with pytest.raises(ValidationError) as raised:
        validate(Failure, data)
    assert raised.value.error_count() == 1


# Outcomes: decision 0012.


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize("dotted", ["yade_version", "steps"])
def test_an_outcome_holds_what_only_the_simulation_knows(dotted: str) -> None:
    """The provenance record's YADE version and steps come from it (REPRO-7)."""
    with pytest.raises(ValidationError, match="Field required") as raised:
        validate(Outcome, changed(load("complete-run/outcome.json"), dotted, DELETE))
    assert raised.value.error_count() == 1


@pytest.mark.req("EXP-11")
def test_an_outcomes_failure_names_one_of_its_reasons() -> None:
    """The same reasons as failure.json's, which the launcher copies them into."""
    data = load("failed-run/outcome.json")
    for reason in ("step-limit", "non-finite", "error"):
        validate(Outcome, changed(data, "failure.reason", reason))
    with pytest.raises(ValidationError) as raised:
        validate(Outcome, changed(data, "failure.reason", "timeout"))
    assert raised.value.error_count() == 1


@pytest.mark.req("EXP-11")
def test_an_outcome_without_a_failure_ran_to_its_end() -> None:
    """The failure is the only part a complete simulation leaves out."""
    assert validate(Outcome, load("complete-run/outcome.json")).failure is None
    failed = validate(Outcome, load("failed-run/outcome.json")).failure
    assert failed is not None
    assert (failed.reason, failed.step) == ("step-limit", 2_000_000)


# The series, as DATA-5 asks.


@pytest.mark.req("EXP-2")
@pytest.mark.parametrize("loading", sorted(SERIES))
def test_series_columns_are_named_once_each_with_a_unit(loading: str) -> None:
    """Each column is defined once, with its unit and meaning (DATA-5)."""
    names = [column.name for column in SERIES[loading]]
    assert len(set(names)) == len(names)
    assert all(column.unit and column.meaning for column in SERIES[loading])


@pytest.mark.req("EXP-2")
def test_packing_arrays_are_named_once_each_with_a_unit() -> None:
    """Each array of `packing.npz` is defined once, with its unit (DATA-5)."""
    names = [array.name for array in PACKING_ARRAYS]
    assert names == ["centers", "radii"]
    assert all(array.unit == "m" and array.meaning for array in PACKING_ARRAYS)


@pytest.mark.req("ARCH-10")
def test_the_example_series_reads_as_its_protocols_columns() -> None:
    """With Python's csv module alone, every value reads as a number."""
    loading = load(RUN_INPUTS)["identity"]["protocol"]["loading"]
    with (V1 / "complete-run/series.csv").open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[0] == [column.name for column in SERIES[loading]]
    values = [float(value) for row in rows[1:] for value in row]
    assert len(values) == (len(rows) - 1) * len(rows[0])
