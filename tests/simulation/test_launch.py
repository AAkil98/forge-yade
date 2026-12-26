# SPDX-License-Identifier: MIT
"""Simulation tests of launching with YADE (src/forge_yade/orchestration/launch.py).

A study made up for the tests runs through the launcher as `forge run` runs
it, into a new data store: one packing of the example recipe in a 40 mm
cube, then two runs from it. One stops at a small strain; the other, with
the blow-up settings of tests/simulation/test_entry.py, ends in a NaN. The
same study then runs into a second store, for R2 (REPRO-10).
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest
from yade import config

from forge_yade.config.study import load_study
from forge_yade.orchestration.claims import Heartbeat
from forge_yade.orchestration.launch import (
    LOG_FILE,
    NAN_CHECK,
    Launched,
    Launcher,
    Options,
    run_study,
)
from forge_yade.orchestration.plan import Plan, make_plan
from forge_yade.provenance.records import code, machine
from forge_yade.schemas.run_directory import (
    FAILURE_FILE,
    PACKING_FILE,
    PROVENANCE_FILE,
    SERIES_FILE,
    SNAPSHOTS,
    Failure,
    PackingProvenance,
    RunProvenance,
    read,
)
from forge_yade.store.directories import PACKINGS, RUNS
from forge_yade.store.layout import init_store

TESTS = Path(__file__).resolve().parents[1]
REPO = TESTS.parent
ENVIRONMENT = "sha256:" + "2" * 64
NAME = "launch-check"

STUDY = """\
# Made up for the simulation tests of launching: its values aren't a study's.
[study]
question = "Do the launcher's records say how YADE's runs ended?"
seed = 1
replicates = 1
key_metrics = ["peak_stress"]

[study.computing]
core_time = 60.0             # s
memory_per_run = 100_000_000 # B
disk = 10_000_000            # B

[base]
specimen = "cube-50mm"
protocol = "uniaxial-compression"

[base.numerics]
time_step_factor = 0.8       # 1
damping = 0.2                # 1

[base.overrides]
"packing.shape.dimensions" = [0.04, 0.04, 0.04]  # m

[[variations]]
"protocol.strain_rate" = -1.0       # 1/s
"protocol.stop_strain" = -2e-3      # 1

[[variations]]
"protocol.strain_rate" = -1e4       # 1/s
"protocol.stop_strain" = -1e9       # 1
"protocol.stop_after_peak" = 1e-12  # 1
"protocol.record_every" = 50_000    # 1
"protocol.max_steps" = 100_000      # 1
"""
"""The study: a run that stops at a small strain, then one that blows up."""


@pytest.fixture(scope="module")
def root(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a folder of the example catalog and the tests' study."""
    made = tmp_path_factory.mktemp("configs")
    shutil.copytree(TESTS / "examples" / "catalog", made / "catalog")
    (made / "studies" / NAME).mkdir(parents=True)
    (made / "studies" / NAME / "study.toml").write_text(STUDY, encoding="utf-8")
    return made


def launched_into(store: Path, root: Path) -> tuple[Plan, list[Launched]]:
    """Make a new data store, launch the study into it, and return what happened."""
    store.mkdir()
    init_store(store, "the test's store")
    plan = make_plan(load_study(root, NAME), store, ENVIRONMENT)
    with Heartbeat() as heartbeat:
        launcher = Launcher(store, REPO, machine(), heartbeat)
        return plan, run_study(plan, launcher, Options())


@pytest.fixture(scope="module")
def first(
    root: Path, tmp_path_factory: pytest.TempPathFactory
) -> tuple[Path, Plan, list[Launched]]:
    """Return the first store, the study's plan, and how each launch ended."""
    store = tmp_path_factory.mktemp("first") / "store"
    return store, *launched_into(store, root)


@pytest.mark.req("REPRO-7", "EXP-10")
def test_the_launcher_records_what_yade_ran(
    first: tuple[Path, Plan, list[Launched]],
) -> None:
    """The packing, then the run that stops at a small strain, each complete."""
    store, plan, launched = first
    assert [(found.kind, found.id, found.state) for found in launched] == [
        ("packing", plan.packings[0].inputs.packing_id, "complete"),
        ("run", plan.runs[0].inputs.run_id, "complete"),
        ("run", plan.runs[1].inputs.run_id, "failed"),
    ]
    packing = plan.packings[0].inputs.packing_id
    record = read(store / PACKINGS / packing / PROVENANCE_FILE, PackingProvenance)
    assert record.yade_version == config.version
    run = plan.runs[0].inputs.run_id
    directory = store / RUNS / run
    record_run = read(directory / PROVENANCE_FILE, RunProvenance)
    assert record_run.yade_version == config.version
    assert record_run.code == code(REPO)
    lines = (directory / SERIES_FILE).read_text(encoding="utf-8").splitlines()
    assert record_run.timing.steps == int(lines[-1].split(",")[0])
    assert record_run.packing.sha256 == record.outputs[PACKING_FILE]


@pytest.mark.req("EXP-11")
def test_a_blow_up_is_recorded_as_non_finite(
    first: tuple[Path, Plan, list[Launched]],
) -> None:
    """From YADE's abort and the log, with no step, and every file kept."""
    store, plan, launched = first
    blown = next(found for found in launched if found.id == plan.runs[1].inputs.run_id)
    assert blown.state == "failed"
    directory = store / RUNS / blown.id
    record = read(directory / FAILURE_FILE, Failure)
    assert (record.reason, record.step) == ("non-finite", None)
    assert record.yade_version == config.version
    assert NAN_CHECK.search(record.message)
    assert NAN_CHECK.search((directory / LOG_FILE).read_text(errors="replace"))
    assert not (directory / PROVENANCE_FILE).exists()


@pytest.mark.req("REPRO-10")
def test_the_same_study_in_another_store_gives_the_same_bytes(
    first: tuple[Path, Plan, list[Launched]],
    root: Path,
    tmp_path: Path,
) -> None:
    """R2 across stores and YADE processes: the packing's and the run's outputs."""
    store, plan, _ = first
    other, again, _ = (tmp_path / "store", *launched_into(tmp_path / "store", root))
    assert again == plan
    packing = plan.packings[0].inputs.packing_id
    run = plan.runs[0].inputs.run_id
    for kind, name, output in (
        (PACKINGS, packing, PACKING_FILE),
        (RUNS, run, SERIES_FILE),
    ):
        made = (other / kind / name / output).read_bytes()
        assert made == (store / kind / name / output).read_bytes()
    records = [
        read(place / RUNS / run / PROVENANCE_FILE, RunProvenance).outputs
        for place in (store, other)
    ]
    assert records[0] == records[1]
    assert any(name.startswith(f"{SNAPSHOTS}/") for name in records[0])
