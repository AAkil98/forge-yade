# SPDX-License-Identifier: MIT
"""Unit tests of planning, src/forge_yade/orchestration/plan.py.

They plan the example studies in tests/examples/ against a temporary data
store, which they fill with directories as a launcher would leave them, made
from the examples in tests/examples/run-directory/1/. Tests that change the
simulation code fingerprint a copy of the package's.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tomllib
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from forge_yade.config.catalog import Catalog
from forge_yade.config.study import Study, load_study, resolve
from forge_yade.orchestration.plan import (
    Plan,
    PlanError,
    make_plan,
    seed,
    with_times,
)
from forge_yade.provenance.fingerprint import PACKAGE
from forge_yade.schemas.run_directory import (
    SEED_LIMIT,
    Machine,
    PackingIdentity,
    PackingInputs,
    RunInputs,
)
from forge_yade.schemas.study import StudyConfig
from forge_yade.store.directories import DirectoryError
from forge_yade.store.layout import init_store
from tests.unit.kinds import copy_compression, write_bending
from tests.unit.stores import complete_packing

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
V1 = EXAMPLES / "run-directory" / "1"
ENVIRONMENT = "sha256:" + "2" * 64
OTHER_ENVIRONMENT = "sha256:" + "3" * 64
MATERIALS = ["cc-400-cpm", "cc-600-cpm", "cc-800-cpm"]

# The density sweep's replicates (§6.2), and the rate check's.
SWEEP_REPLICATES = 14
RATE_REPLICATES = 3

# Seeds as they were first derived, by study seed, replicate and purpose.
PINNED = {
    (20261216, 1, "packing"): 2108042054,
    (20261216, 2, "packing"): 833715730,
    (20261216, 3, "packing"): 217658773,
    (7, 1, "packing"): 1589610018,
    (20261216, 1, "pores"): 1617263509,
}


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """Return a new, empty data store."""
    made = tmp_path / "store"
    made.mkdir()
    init_store(made, "the test's store")
    return made


@pytest.fixture
def package(tmp_path: Path) -> Path:
    """Return a copy of the package's simulation code, for a test to change."""
    copied = tmp_path / "forge_yade"
    for folder in ("sim", "schemas"):
        shutil.copytree(
            PACKAGE / folder,
            copied / folder,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    return copied


def planned(
    store: Path,
    name: str = "density-sweep",
    package: Path = PACKAGE,
    environment: str = ENVIRONMENT,
    root: Path = EXAMPLES,
) -> Plan:
    """Return the plan of an example study."""
    return make_plan(load_study(root, name), store, environment, package)


def change(package: Path, name: str) -> None:
    """Change a file of the copied package's code."""
    path = package / name
    path.write_text(path.read_text() + "# changed\n")


def load(name: str) -> dict[str, Any]:
    """Return a version-1 example's contents."""
    data: dict[str, Any] = json.loads((V1 / name).read_text(encoding="utf-8"))
    return data


def write(path: Path, data: object) -> None:
    """Write data as a JSON file, making its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data), encoding="utf-8")


def complete_run(store: Path, inputs: RunInputs) -> None:
    """Leave a run's directory complete, with the example's series."""
    directory = store / "runs" / inputs.run_id
    series = (V1 / "complete-run/series.csv").read_bytes()
    record = load("complete-run/provenance.json")
    record["run_id"] = inputs.run_id
    record["inputs"] = inputs.model_dump(mode="json")
    record["packing"]["packing_id"] = inputs.identity.packing_id
    record["outputs"] = {"series.csv": hashlib.sha256(series).hexdigest()}
    write(directory / "inputs.json", record["inputs"])
    (directory / "series.csv").write_bytes(series)
    write(directory / "provenance.json", record)


def failed_run(store: Path, inputs: RunInputs) -> None:
    """Leave a run's directory with its failure recorded (EXP-11)."""
    directory = store / "runs" / inputs.run_id
    write(directory / "inputs.json", inputs.model_dump(mode="json"))
    write(directory / "failure.json", load("failed-run/failure.json"))


def claimed_run(store: Path, inputs: RunInputs) -> None:
    """Leave a run's directory claimed by a launcher, as while it runs."""
    directory = store / "runs" / inputs.run_id
    write(directory / "inputs.json", inputs.model_dump(mode="json"))
    write(directory / ".claim/owner.json", load("claimed-run/.claim/owner.json"))


def states(plan: Plan) -> list[str]:
    """Return the state of each run, in the plan's order."""
    return [run.state for run in plan.runs]


def contents(folder: Path) -> dict[str, bytes]:
    """Return every file under a folder, by path, with its bytes."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


# Tests of seeds, for REPRO-3.


@pytest.mark.req("REPRO-3")
def test_replicate_k_uses_the_same_seed_in_every_variation(store: Path) -> None:
    """And each replicate its own, derived from the study's seed."""
    plan = planned(store)
    seeds = {p.inputs.packing_id: p.inputs.identity.seed for p in plan.packings}
    for replicate in range(1, SWEEP_REPLICATES + 1):
        found = {
            seeds[run.inputs.identity.packing_id]
            for run in plan.runs
            if run.replicate == replicate
        }
        assert found == {seed(20261216, replicate, "packing")}
    assert len(set(seeds.values())) == SWEEP_REPLICATES


@pytest.mark.req("REPRO-3")
def test_seeds_are_derived_as_they_were() -> None:
    """Changing the derivation would change every run ID (ARCH-11)."""
    assert {key: seed(*key) for key in PINNED} == PINNED


@pytest.mark.req("REPRO-3")
def test_seeds_are_ones_yade_takes() -> None:
    """YADE's makeCloud takes its seed as a C int; the schema refuses others."""
    found = [seed(s, k, "packing") for s in range(20) for k in range(1, 20)]
    assert all(0 <= value < SEED_LIMIT for value in found)
    identity = load("packing/inputs.json")["identity"]
    identity["seed"] = SEED_LIMIT
    with pytest.raises(ValidationError, match="less than 2147483648"):
        PackingIdentity.model_validate_json(json.dumps(identity))


# Tests of the packings and runs planned, for EXP-3, EXP-5, EXP-6 and EXP-8.


@pytest.mark.req("EXP-8", "EXP-3")
def test_variations_share_each_replicates_packing(store: Path) -> None:
    """§6.2's example: 3 variations of 14 replicates, from 14 packings."""
    plan = planned(store)
    assert len(plan.packings) == SWEEP_REPLICATES
    assert [(run.variation, run.replicate) for run in plan.runs] == [
        (f"specimen.material={material}", replicate)
        for material in MATERIALS
        for replicate in range(1, SWEEP_REPLICATES + 1)
    ]
    for replicate in range(1, SWEEP_REPLICATES + 1):
        shared = {
            run.inputs.identity.packing_id
            for run in plan.runs
            if run.replicate == replicate
        }
        assert len(shared) == 1
    recipe = Catalog(EXAMPLES).packing("cube-50mm")
    for packing in plan.packings:
        assert packing.inputs.identity.recipe == recipe
        assert packing.inputs.description.recipe == "cube-50mm"


@pytest.mark.req("EXP-8")
def test_listed_variations_with_one_recipe_share_packings(store: Path) -> None:
    """The rate check's 2 variations of 3 replicates: 6 runs, 3 packings."""
    plan = planned(store, "rate-check")
    assert len(plan.runs) == 2 * RATE_REPLICATES
    assert len(plan.packings) == RATE_REPLICATES


@pytest.mark.req("EXP-5")
def test_every_input_is_explicit_and_reads_back(store: Path) -> None:
    """As the launcher will write them, with nothing left to a default."""
    plan = planned(store, "rate-check")
    config = load_study(EXAMPLES, "rate-check").config
    for run in plan.runs:
        text = run.inputs.model_dump_json()
        assert RunInputs.model_validate_json(text) == run.inputs
        identity = json.loads(text)["identity"]
        assert identity["numerics"]["threads"] == config.base.numerics.threads
        assert identity["environment_id"] == ENVIRONMENT
    for packing in plan.packings:
        text = packing.inputs.model_dump_json()
        assert PackingInputs.model_validate_json(text) == packing.inputs
    assert config.variations is not None
    first, second = plan.runs[0], plan.runs[RATE_REPLICATES]
    for run, listed in zip((first, second), config.variations, strict=True):
        protocol = run.inputs.identity.protocol.model_dump()
        for path, value in listed.items():
            assert protocol[path.removeprefix("protocol.")] == value


@pytest.mark.req("EXP-6")
def test_a_runs_identity_holds_its_values_and_its_description_their_source(
    store: Path,
) -> None:
    """Where the values come from is recorded, not hashed (decision 0008)."""
    run = planned(store).runs[0]
    assert "origin" not in run.inputs.identity.material.model_dump()
    assert run.inputs.description.origin.references == ["doi:10.0000/made-up"]
    assert run.inputs.description.material == "cc-400-cpm"


@pytest.mark.req("EXP-5", "EXP-7")
def test_planning_writes_nothing(store: Path) -> None:
    """Not even to directories it finds (run-directory.md §4)."""
    first = planned(store)
    complete_packing(store, first.packings[0].inputs)
    complete_run(store, first.runs[0].inputs)
    failed_run(store, first.runs[1].inputs)
    claimed_run(store, first.runs[2].inputs)
    before = contents(store)
    planned(store)
    assert contents(store) == before


@pytest.mark.req("EXP-6")
@pytest.mark.parametrize("name", ["sim/run.py", "schemas/catalog.py"])
def test_every_id_changes_with_the_simulation_code(
    store: Path, package: Path, name: str
) -> None:
    """Runs made with different code never share a directory."""
    before = planned(store, package=package)
    change(package, name)
    after = planned(store, package=package)
    for old, new in zip(before.runs, after.runs, strict=True):
        assert new.inputs.run_id != old.inputs.run_id
    for old_packing, new_packing in zip(before.packings, after.packings, strict=True):
        assert new_packing.inputs.packing_id != old_packing.inputs.packing_id


@pytest.mark.req("EXP-6")
def test_adding_a_kind_of_test_changes_no_id(store: Path, tmp_path: Path) -> None:
    """Its plugin isn't the runs' code (EXP-6)."""
    root = Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))
    before = planned(store, root=root)
    write_bending(root)
    assert planned(store, root=root) == before


@pytest.mark.req("EXP-6")
def test_renaming_a_catalog_entry_changes_no_id(store: Path, tmp_path: Path) -> None:
    """Names are described, not hashed, so renaming re-runs nothing."""
    root = Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))
    materials = root / "catalog/materials"
    (materials / "cc-400-cpm.toml").rename(materials / "cc-400-renamed.toml")
    study = root / "studies/density-sweep/study.toml"
    study.write_text(study.read_text().replace('"cc-400-cpm"', '"cc-400-renamed"'))
    before = planned(store)
    after = planned(store, root=root)
    assert [r.inputs.run_id for r in after.runs] == [
        r.inputs.run_id for r in before.runs
    ]
    assert after.runs[0].inputs.description.material == "cc-400-renamed"


@pytest.mark.req("EXP-6", "ENV-4")
def test_every_id_changes_with_the_environment(store: Path) -> None:
    """Runs made in different environments never share a directory."""
    before = planned(store)
    after = planned(store, environment=OTHER_ENVIRONMENT)
    old = {r.inputs.run_id for r in before.runs} | {
        p.inputs.packing_id for p in before.packings
    }
    new = {r.inputs.run_id for r in after.runs} | {
        p.inputs.packing_id for p in after.packings
    }
    assert not old & new


@pytest.mark.req("EXP-6")
@pytest.mark.parametrize("environment", ["", "latest", "sha256:" + "2" * 63])
def test_an_environment_id_that_isnt_a_digest_is_an_error(
    store: Path, environment: str
) -> None:
    """The environment is named by its image's digest (ENV-9)."""
    with pytest.raises(PlanError, match="the environment ID isn't an image digest"):
        planned(store, environment=environment)


@pytest.mark.req("EXP-3")
def test_variations_that_are_the_same_runs_are_an_error(store: Path) -> None:
    """Named differently, both set what the base sets already."""
    data = tomllib.loads((EXAMPLES / "studies/density-sweep/study.toml").read_text())
    del data["sweep"]
    data["variations"] = [
        {"numerics.damping": 0.2},
        {"numerics.time_step_factor": 0.8},
    ]
    config = StudyConfig.model_validate(data)
    variations = resolve(config, Catalog(EXAMPLES), "studies/twins/study.toml")
    study = Study(name="twins", config=config, variations=variations)
    with pytest.raises(PlanError) as raised:
        make_plan(study, store, ENVIRONMENT)
    assert str(raised.value) == (
        "variation 'numerics.damping=0.2', replicate 1 and variation"
        " 'numerics.time_step_factor=0.8', replicate 1 are the same run,"
        " so the study would count it twice (EXP-3)"
    )


# Tests of what each run needs, for EXP-7.


@pytest.mark.req("EXP-7")
def test_in_an_empty_store_everything_is_new(store: Path) -> None:
    """Nothing has run yet."""
    plan = planned(store)
    assert set(states(plan)) == {"new"}
    assert {packing.state for packing in plan.packings} == {"new"}


@pytest.mark.req("EXP-7", "EXP-11")
def test_each_run_has_its_directorys_state(store: Path) -> None:
    """Complete is done, a failure failed, and a run in progress still new."""
    first = planned(store)
    complete_packing(store, first.packings[0].inputs)
    complete_run(store, first.runs[0].inputs)
    failed_run(store, first.runs[1].inputs)
    claimed_run(store, first.runs[2].inputs)
    plan = planned(store)
    assert states(plan)[:3] == ["done", "failed", "new"]
    assert set(states(plan)[3:]) == {"new"}
    assert plan.packings[0].state == "done"
    assert {packing.state for packing in plan.packings[1:]} == {"new"}


@pytest.mark.req("EXP-7")
def test_runs_made_with_other_code_are_stale(store: Path, package: Path) -> None:
    """A packing's code changed, and with it every run's (EXP-6)."""
    old = planned(store, package=package)
    complete_packing(store, old.packings[0].inputs)
    complete_run(store, old.runs[0].inputs)
    failed_run(store, old.runs[14].inputs)
    change(package, "sim/packing.py")
    plan = planned(store, package=package)
    assert plan.packings[0].state == "stale"
    assert {packing.state for packing in plan.packings[1:]} == {"new"}
    assert plan.runs[0].state == "stale"
    # A failure with older code doesn't make a run stale: it's run again.
    assert plan.runs[14].state == "new"
    assert set(states(plan)) == {"stale", "new"}


@pytest.mark.req("EXP-7")
def test_a_run_whose_test_changed_is_stale_on_its_own_packing(
    store: Path, tmp_path: Path
) -> None:
    """A test's loading isn't packing code, so the packing is still done."""
    old = planned(store)
    complete_packing(store, old.packings[0].inputs)
    complete_run(store, old.runs[0].inputs)
    root = Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))
    script = copy_compression(root) / "loading.py"
    assert planned(store, root=root).runs[0].state == "done"
    script.write_text(script.read_text() + "# changed\n")
    plan = planned(store, root=root)
    assert plan.packings[0].state == "done"
    assert plan.runs[0].state == "stale"
    assert plan.runs[0].inputs.identity.packing_id == old.packings[0].inputs.packing_id


@pytest.mark.req("EXP-7")
def test_a_runs_own_directory_comes_before_its_stale_ones(
    store: Path, package: Path
) -> None:
    """Once the current code has run it, it's failed or done, not stale."""
    old = planned(store, package=package)
    complete_packing(store, old.packings[0].inputs)
    complete_run(store, old.runs[0].inputs)
    change(package, "sim/run.py")
    current = planned(store, package=package)
    claimed_run(store, current.runs[0].inputs)
    assert planned(store, package=package).runs[0].state == "new"
    shutil.rmtree(store / "runs" / current.runs[0].inputs.run_id)
    failed_run(store, current.runs[0].inputs)
    assert planned(store, package=package).runs[0].state == "failed"


@pytest.mark.req("EXP-7", "ENV-4")
def test_runs_from_another_environment_are_neither_done_nor_stale(
    store: Path,
) -> None:
    """Stale means other code, not another environment.

    So a study never mixes them: once the environment changes, all of it is new.
    """
    elsewhere = planned(store, environment=OTHER_ENVIRONMENT)
    complete_packing(store, elsewhere.packings[0].inputs)
    complete_run(store, elsewhere.runs[0].inputs)
    plan = planned(store)
    assert set(states(plan)) == {"new"}
    assert {r.inputs.identity.environment_id for r in plan.runs} == {ENVIRONMENT}


@pytest.mark.req("EXP-7")
def test_a_stale_run_without_its_packing_in_the_store_is_new(
    store: Path, package: Path
) -> None:
    """Its packing's inputs can't be compared, so it can't be matched."""
    old = planned(store, package=package)
    complete_run(store, old.runs[0].inputs)
    change(package, "sim/run.py")
    assert planned(store, package=package).runs[0].state == "new"


@pytest.mark.req("DATA-3")
def test_a_damaged_directory_stops_planning(store: Path) -> None:
    """A complete directory never changes, so a person has to look at it."""
    first = planned(store)
    complete_run(store, first.runs[0].inputs)
    series = store / "runs" / first.runs[0].inputs.run_id / "series.csv"
    series.write_bytes(series.read_bytes() + b"1,0,0,0\n")
    with pytest.raises(DirectoryError, match=r"series\.csv doesn't match its checksum"):
        planned(store)


# How long each should take, for APP-14.


def took(folder: Path, seconds: float, cpu: str | None = None) -> None:
    """Have a complete directory's record say how long it took, and on what."""
    path = folder / "provenance.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    record["timing"]["duration"] = seconds
    if cpu is not None:
        record["machine"]["cpu"] = cpu
    write(path, record)


def this_machine() -> Machine:
    """Return the machine that the examples were made on."""
    return Machine.model_validate(load("complete-run/provenance.json")["machine"])


@pytest.mark.req("APP-14")
def test_a_run_should_take_as_long_as_its_variations_did(store: Path) -> None:
    """On average; one of a variation that never finished, as long as the others."""
    plan = planned(store, "rate-check")
    first, other = plan.runs[:RATE_REPLICATES], plan.runs[RATE_REPLICATES:]
    for packing, seconds in zip(plan.packings, (20.0, 30.0, 40.0), strict=True):
        complete_packing(store, packing.inputs)
        took(store / "packings" / packing.inputs.packing_id, seconds)
    for run, seconds in zip(first[:2], (100.0, 200.0), strict=True):
        complete_run(store, run.inputs)
        took(store / "runs" / run.inputs.run_id, seconds)
    found = with_times(planned(store, "rate-check"), store, this_machine())
    assert [p.expected_time for p in found.packings] == [30.0] * RATE_REPLICATES
    assert [r.expected_time for r in found.runs] == [150.0] * 2 * RATE_REPLICATES
    complete_run(store, other[0].inputs)
    took(store / "runs" / other[0].inputs.run_id, 1000.0)
    found = with_times(planned(store, "rate-check"), store, this_machine())
    expected = [150.0] * RATE_REPLICATES + [1000.0] * RATE_REPLICATES
    assert [r.expected_time for r in found.runs] == expected


@pytest.mark.req("APP-14", "EXP-7")
def test_runs_made_with_other_code_say_how_long_too(store: Path, package: Path) -> None:
    """They're stale, and took as long."""
    before = planned(store, "rate-check", package)
    for packing in before.packings:
        complete_packing(store, packing.inputs)
    complete_run(store, before.runs[0].inputs)
    took(store / "runs" / before.runs[0].inputs.run_id, 70.0)
    change(package, "sim/run.py")
    plan = with_times(planned(store, "rate-check", package), store, this_machine())
    assert plan.runs[0].state == "stale"
    assert {run.expected_time for run in plan.runs} == {70.0}


@pytest.mark.req("APP-14")
@pytest.mark.parametrize("why", ["another study", "another computer", "nothing"])
def test_nothing_else_says_how_long_a_run_takes(store: Path, why: str) -> None:
    """Neither another study's runs, nor those of a computer with another CPU."""
    source = planned(store, "density-sweep" if why == "another study" else "rate-check")
    if why != "nothing":
        complete_packing(store, source.packings[0].inputs)
        complete_run(store, source.runs[0].inputs)
        cpu = "another CPU" if why == "another computer" else None
        took(store / "packings" / source.packings[0].inputs.packing_id, 5.0, cpu)
        took(store / "runs" / source.runs[0].inputs.run_id, 50.0, cpu)
    plan = with_times(planned(store, "rate-check"), store, this_machine())
    assert {run.expected_time for run in plan.runs} == {None}
    assert {packing.expected_time for packing in plan.packings} == {None}
