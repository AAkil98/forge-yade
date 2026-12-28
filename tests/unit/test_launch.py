# SPDX-License-Identifier: MIT
"""Unit tests of launching (src/forge_yade/orchestration/launch.py).

YADE is played by a stand-in, tests/unit/stand_in_yade.py, which ends as
each test asks (decision 0012). The packing and run are the examples of
tests/examples/run-directory/1/; the data store, a new one for each test;
the code, a test repo's; the machine, made up.
"""

from __future__ import annotations

import json
import os
import shutil
import signal
import sys
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade.config.study import load_study
from forge_yade.orchestration.claims import (
    ABANDONED_AFTER,
    ATTEMPTS,
    BROKEN,
    CLAIM,
    HEARTBEAT_FILE,
    Heartbeat,
    claim,
)
from forge_yade.orchestration.launch import (
    LOG_FILE,
    Launched,
    Launcher,
    Options,
    ending,
    outputs,
    run_study,
)
from forge_yade.orchestration.plan import Plan, make_plan
from forge_yade.schemas.run_directory import (
    FAILURE_FILE,
    INPUTS_FILE,
    OUTCOME_FILE,
    PACKING_FILE,
    PROVENANCE_FILE,
    SERIES_FILE,
    Failure,
    Machine,
    Outcome,
    PackingInputs,
    PackingProvenance,
    RunInputs,
    RunProvenance,
    Stopped,
    read,
)
from forge_yade.store.directories import PACKINGS, RUNS, checksum
from forge_yade.store.layout import init_store
from tests.unit import stand_in_yade
from tests.unit.kinds import COMPRESSION, copy_compression
from tests.unit.repos import git, make_repo

if TYPE_CHECKING:
    from collections.abc import Iterator

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"
STAND_IN = Path(stand_in_yade.__file__)
MACHINE = Machine(architecture="arm64", cpu="a test CPU", cpus=1, memory=1, os="Linux")
STEPS = stand_in_yade.STEPS
WAIT = 30.0
"""Seconds a test waits for the stand-in before it gives up."""


@pytest.fixture
def store(tmp_path: Path) -> Path:
    """Return a new, empty data store."""
    made = tmp_path / "store"
    made.mkdir()
    init_store(made, "the test's store")
    return made


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return the repo whose code the records name."""
    return make_repo(tmp_path / "repo")


@pytest.fixture
def launcher(store: Path, repo: Path) -> Iterator[Launcher]:
    """Return a launcher that starts the stand-in instead of YADE."""
    with Heartbeat() as heartbeat:
        yield Launcher(
            store, repo, MACHINE, heartbeat, yade=(sys.executable, str(STAND_IN))
        )


def ends(monkeypatch: pytest.MonkeyPatch, how: str, kind: str = "") -> None:
    """Make the stand-in end as `how` says, from now on: for `kind`, or for all."""
    assert how in stand_in_yade.ENDINGS
    monkeypatch.setenv(f"STAND_IN_{kind.upper()}" if kind else "STAND_IN", how)


def packing_inputs() -> PackingInputs:
    """Return the example packing's inputs."""
    return read(EXAMPLES / "packing" / INPUTS_FILE, PackingInputs)


def run_inputs() -> RunInputs:
    """Return the example run's inputs, which name the example packing."""
    return read(EXAMPLES / "complete-run" / INPUTS_FILE, RunInputs)


@pytest.fixture
def packing(launcher: Launcher, store: Path) -> Path:
    """Return the example packing's directory, made complete by the stand-in."""
    assert launcher.packing(packing_inputs()).state == "complete"
    return store / PACKINGS / packing_inputs().packing_id


def run_directory(store: Path) -> Path:
    """Return the example run's directory in the store."""
    return store / RUNS / run_inputs().run_id


def started(directory: Path) -> dict[str, object]:
    """Return how the stand-in says it was started, from the log."""
    for line in (directory / LOG_FILE).read_text(encoding="utf-8").splitlines():
        if line.startswith(stand_in_yade.STARTED):
            found: dict[str, object] = json.loads(
                line.removeprefix(stand_in_yade.STARTED)
            )
            return found
    message = f"the stand-in's log in {directory} doesn't say how it started"
    raise AssertionError(message)


# Tests of complete packings and runs, for REPRO-7 and run-directory.md §4.


@pytest.mark.req("REPRO-7", "ARCH-2")
def test_a_complete_packing_has_its_provenance(
    launcher: Launcher, store: Path, repo: Path
) -> None:
    """The record holds what the launcher measured and what YADE said."""
    inputs = packing_inputs()
    launched = launcher.packing(inputs)
    assert (launched.kind, launched.id, launched.state) == (
        "packing",
        inputs.packing_id,
        "complete",
    )
    directory = store / PACKINGS / inputs.packing_id
    record = read(directory / PROVENANCE_FILE, PackingProvenance)
    assert record.inputs == inputs
    assert record.code.commit == git(repo, "rev-parse", "HEAD").strip()
    assert (record.yade_version, record.machine) == (stand_in_yade.VERSION, MACHINE)
    assert record.timing.exit_status == 0
    assert record.timing.started <= record.timing.ended
    assert record.outputs == {PACKING_FILE: checksum(directory / PACKING_FILE)}
    files = {path.name for path in directory.iterdir()}
    assert files == {INPUTS_FILE, PACKING_FILE, LOG_FILE, OUTCOME_FILE, PROVENANCE_FILE}


@pytest.mark.req("REPRO-5", "ARCH-2")
def test_yade_starts_on_the_entry_alone_in_a_folder_of_its_own(
    launcher: Launcher, packing: Path
) -> None:
    """On the inputs' threads, with HOME and TMPDIR its working folder, then gone."""
    seen = started(packing)
    threads = packing_inputs().identity.recipe.method.numerics.threads
    arguments = seen["arguments"]
    assert isinstance(arguments, list)
    assert arguments[:3] == [f"-j{threads}", "-n", "-x"]
    assert Path(arguments[3]).name == "__main__.py"
    assert arguments[4:] == ["packing", str(packing)]
    assert seen["home"] == seen["tmpdir"] == seen["cwd"]
    assert seen["omp_num_threads"] == str(threads)
    assert not Path(str(seen["cwd"])).exists()
    assert not launcher.stopped


@pytest.mark.req("REPRO-7", "ARCH-2")
def test_a_complete_run_has_its_provenance(
    launcher: Launcher, store: Path, packing: Path
) -> None:
    """The steps YADE ran, and the packing it read by ID and checksum."""
    inputs = run_inputs()
    assert launcher.run(inputs, COMPRESSION).state == "complete"
    directory = run_directory(store)
    record = read(directory / PROVENANCE_FILE, RunProvenance)
    assert record.timing.steps == stand_in_yade.STEPS
    assert record.packing.packing_id == inputs.identity.packing_id
    assert record.packing.sha256 == checksum(packing / PACKING_FILE)
    assert record.outputs == {SERIES_FILE: checksum(directory / SERIES_FILE)}
    assert (record.attempts, record.resumed) == (0, False)
    arguments = started(directory)["arguments"]
    assert isinstance(arguments, list)
    assert arguments[0] == f"-j{inputs.identity.numerics.threads}"
    assert arguments[4:7] == ["run", str(directory), str(packing)]
    script = str(COMPRESSION.folder / "loading.py")
    assert arguments[7:] == [script, "axial_strain,axial_stress"]


@pytest.mark.req("REPRO-4")
def test_every_file_the_simulation_writes_is_an_output(tmp_path: Path) -> None:
    """In folders too; but not the records, the log, the claims or attempts."""
    for name in (
        "series.csv",
        "snapshots/000000101.vtp",
        INPUTS_FILE,
        LOG_FILE,
        OUTCOME_FILE,
        FAILURE_FILE,
        f"{CLAIM}/owner.json",
        f"{BROKEN}1/owner.json",
        f"{ATTEMPTS}/1/series.csv",
        "checkpoint/1.xml",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    assert set(outputs(tmp_path)) == {"series.csv", "snapshots/000000101.vtp"}


# Tests of failures, for EXP-11 and decision 0012.


@pytest.mark.req("EXP-11")
@pytest.mark.usefixtures("packing")
@pytest.mark.parametrize(
    ("how", "expected"),
    [
        ("step-limit", ("step-limit", STEPS, "the stand-in's failure")),
        ("blow-up", ("non-finite", None, "Verification `!math::isnan(sigmaN)'")),
        ("abort", ("error", None, "killed by SIGABRT without writing outcome.json")),
        ("exception", ("error", None, "exited with 1 without writing outcome.json")),
        ("exit-3", ("error", None, "exited with 3 without writing outcome.json")),
        ("no-outcome", ("error", None, "exited with 0 without writing outcome.json")),
        ("no-output", ("error", None, "without its outputs: series.csv")),
        ("bad-outcome", ("error", None, "outcome.json can't be read")),
    ],
)
def test_each_way_a_run_can_fail_is_recorded(
    monkeypatch: pytest.MonkeyPatch,
    launcher: Launcher,
    store: Path,
    how: str,
    expected: tuple[str, int | None, str],
) -> None:
    """With the reason and step, every file kept, and the claim released."""
    reason, step, words = expected
    ends(monkeypatch, how)
    launched = launcher.run(run_inputs(), COMPRESSION)
    assert launched.state == "failed"
    assert launched.failure is not None
    directory = run_directory(store)
    record = read(directory / FAILURE_FILE, Failure)
    assert (record.reason, record.step) == (reason, step)
    assert words in record.message
    assert launched.failure.message == record.message
    assert record.yade_version == stand_in_yade.VERSION
    assert (record.machine, record.code.uncommitted) == (MACHINE, False)
    assert not (directory / PROVENANCE_FILE).exists()
    assert not (directory / CLAIM).exists()
    assert {INPUTS_FILE, LOG_FILE} <= {path.name for path in directory.iterdir()}


@pytest.mark.req("EXP-11")
@pytest.mark.usefixtures("packing")
def test_a_traceback_names_its_exception_in_the_failure(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """The log's last line says what went wrong; the whole log is kept."""
    ends(monkeypatch, "exception")
    launcher.run(run_inputs(), COMPRESSION)
    record = read(run_directory(store) / FAILURE_FILE, Failure)
    assert record.message.endswith(
        "the log's last line: RuntimeError: the stand-in's uncaught exception"
    )


@pytest.mark.req("EXP-11")
@pytest.mark.parametrize(
    ("status", "log", "found"),
    [
        (-signal.SIGABRT, "Verification `!isinf(epsN)' failed!\n", "non-finite"),
        (
            -signal.SIGABRT,
            "\x1b[91mVerification `!std::isnan(x)' failed!\x1b[0m",
            "non-finite",
        ),
        (-signal.SIGABRT, "Verification `x > 0' failed!\n", "error"),
        (-signal.SIGKILL, "Verification `!isnan(x)' failed!\n", "error"),
        (134, "Verification `!isnan(x)' failed!\n", "error"),
    ],
)
def test_only_an_abort_after_a_failed_nan_check_is_non_finite(
    status: int, log: str, found: str
) -> None:
    """Any other abort, or a NaN check that didn't abort YADE, is an error."""
    end = ending(status, None, log, [])
    assert isinstance(end, Stopped)
    assert (end.reason, end.step) == (found, None)


@pytest.mark.req("EXP-11")
def test_an_outcome_that_contradicts_the_exit_status_is_an_error() -> None:
    """Exit 0 with a failure, or 1 without one, is neither complete nor its failure."""
    complete = read(EXAMPLES / "complete-run" / OUTCOME_FILE, Outcome)
    failed = read(EXAMPLES / "failed-run" / OUTCOME_FILE, Outcome)
    assert ending(0, complete, "", []) == complete
    assert ending(1, failed, "", []) == failed.failure
    for status, outcome in ((0, failed), (1, complete)):
        end = ending(status, outcome, "the last line\n", [])
        assert isinstance(end, Stopped)
        assert end.reason == "error"
        assert end.message.endswith("the log's last line: the last line")


@pytest.mark.req("EXP-11")
@pytest.mark.usefixtures("packing")
def test_a_failed_run_is_rerun_only_on_request(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """Then its attempt is set aside, and the provenance counts it."""
    ends(monkeypatch, "step-limit")
    launcher.run(run_inputs(), COMPRESSION)
    directory = run_directory(store)
    before = sorted(path.name for path in directory.iterdir())
    ends(monkeypatch, "complete")
    again = launcher.run(run_inputs(), COMPRESSION)
    assert (again.state, again.failure is not None) == ("failed", True)
    assert sorted(path.name for path in directory.iterdir()) == before
    assert launcher.run(run_inputs(), COMPRESSION, retry=True).state == "complete"
    assert read(directory / PROVENANCE_FILE, RunProvenance).attempts == 1
    kept = {path.name for path in (directory / ATTEMPTS / "1").iterdir()}
    assert kept == {INPUTS_FILE, SERIES_FILE, LOG_FILE, OUTCOME_FILE, FAILURE_FILE}


# Tests of claims met while launching, for run-directory.md §3 to §5.


@pytest.mark.req("EXP-10")
@pytest.mark.usefixtures("packing")
def test_a_run_another_launcher_holds_is_left_alone(
    launcher: Launcher, store: Path
) -> None:
    """Its claim is live, so nothing in the directory changes."""
    directory = run_directory(store)
    assert claim(directory)
    assert launcher.run(run_inputs(), COMPRESSION).state == "held"
    assert [path.name for path in directory.iterdir()] == [CLAIM]


def abandon(directory: Path) -> None:
    """Make the directory's claim abandoned: its heartbeat 16 minutes old."""
    then = time.time_ns() - int((ABANDONED_AFTER + 60) * 1e9)
    os.utime(directory / CLAIM / HEARTBEAT_FILE, ns=(then, then))


@pytest.mark.req("EXP-10", "EXP-12")
@pytest.mark.usefixtures("packing")
def test_an_interrupted_run_is_taken_over_and_started_over(
    launcher: Launcher, store: Path
) -> None:
    """Without a checkpoint, its attempt is set aside; the broken claim goes."""
    directory = run_directory(store)
    claim(directory)
    (directory / INPUTS_FILE).write_text("the interrupted attempt's\n")
    (directory / SERIES_FILE).write_text("some rows\n")
    abandon(directory)
    assert launcher.run(run_inputs(), COMPRESSION).state == "complete"
    names = {path.name for path in directory.iterdir()}
    assert not [name for name in names if name.startswith((CLAIM, BROKEN))]
    kept = directory / ATTEMPTS / "1"
    assert (kept / SERIES_FILE).read_text() == "some rows\n"
    assert read(directory / PROVENANCE_FILE, RunProvenance).attempts == 1


@pytest.mark.req("EXP-10", "DATA-3")
@pytest.mark.parametrize("left", [False, True], ids=["tidy", "claim left"])
@pytest.mark.usefixtures("packing")
def test_a_run_complete_by_the_time_it_is_claimed_is_never_redone(
    launcher: Launcher, store: Path, *, left: bool
) -> None:
    """Even after a crash between writing provenance.json and tidying (§4)."""
    directory = run_directory(store)
    shutil.copytree(EXAMPLES / "complete-run", directory)
    if left:
        claim(directory)
        abandon(directory)
    before = {
        path.name: path.read_bytes() for path in directory.iterdir() if path.is_file()
    }
    assert launcher.run(run_inputs(), COMPRESSION).state == "done"
    after = {path.name: path.read_bytes() for path in directory.iterdir()}
    assert after == before


@pytest.mark.req("EXP-10", "EXP-11")
@pytest.mark.parametrize(
    "crash",
    ["claimed", "inputs written", "outputs written", "outcome written"],
)
@pytest.mark.usefixtures("packing")
def test_a_run_whose_launcher_crashed_is_never_complete_without_its_outputs(
    launcher: Launcher, store: Path, crash: str
) -> None:
    """Whatever the crash left is set aside, and the run is carried out anew (§4)."""
    directory = run_directory(store)
    claim(directory)
    steps = ["claimed", "inputs written", "outputs written", "outcome written"]
    done = steps[: steps.index(crash) + 1]
    if "inputs written" in done:
        shutil.copy(EXAMPLES / "complete-run" / INPUTS_FILE, directory)
    if "outputs written" in done:
        (directory / SERIES_FILE).write_text("half a series\n")
    if "outcome written" in done:
        shutil.copy(EXAMPLES / "complete-run" / OUTCOME_FILE, directory)
    abandon(directory)
    assert launcher.run(run_inputs(), COMPRESSION).state == "complete"
    record = read(directory / PROVENANCE_FILE, RunProvenance)
    assert record.outputs == {SERIES_FILE: checksum(directory / SERIES_FILE)}
    assert (directory / SERIES_FILE).read_text() != "half a series\n"


# Tests of stopping, for decision 0012.


@pytest.mark.req("EXP-10")
@pytest.mark.usefixtures("packing")
def test_a_stopped_launcher_records_nothing_and_releases_its_claims(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """The run is left interrupted, and nothing more is launched."""
    ends(monkeypatch, "hang")
    results = []
    thread = threading.Thread(
        target=lambda: results.append(launcher.run(run_inputs(), COMPRESSION))
    )
    thread.start()
    directory = run_directory(store)
    deadline = time.monotonic() + WAIT
    while not (directory / LOG_FILE).is_file() or not started_yet(directory):
        assert time.monotonic() < deadline, "the stand-in didn't start"
        time.sleep(0.05)
    launcher.stop()
    thread.join(WAIT)
    assert not thread.is_alive()
    assert [launched.state for launched in results] == ["interrupted"]
    names = {path.name for path in directory.iterdir()}
    assert names == {INPUTS_FILE, LOG_FILE}
    assert launcher.packing(packing_inputs()).state == "interrupted"


def started_yet(directory: Path) -> bool:
    """Return whether the stand-in has said how it started."""
    return stand_in_yade.STARTED in (directory / LOG_FILE).read_text(encoding="utf-8")


@pytest.mark.req("REPRO-7")
def test_the_yade_version_comes_from_yade_when_no_outcome_says_it(
    launcher: Launcher,
) -> None:
    """Asked once, from `yade --version`."""
    assert launcher.yade_version() == stand_in_yade.VERSION


# Tests of launching a study, for EXP-7, EXP-9, EXP-10 and decision 0012.

STUDIES = Path(__file__).resolve().parents[1] / "examples"
ENVIRONMENT = "sha256:" + "2" * 64
JOBS = 2
"""YADE processes at once, in the test that counts them."""


def plan_of(store: Path, root: Path = STUDIES) -> Plan:
    """Plan the example rate check: 2 variations of 3 replicates, 3 packings."""
    return make_plan(load_study(root, "rate-check"), store, ENVIRONMENT)


def states(launched: list[Launched], kind: str) -> list[str]:
    """Return how each packing or each run ended, sorted."""
    return sorted(found.state for found in launched if found.kind == kind)


@pytest.mark.req("EXP-10", "EXP-9")
def test_a_study_makes_its_packings_then_its_runs(
    launcher: Launcher, store: Path
) -> None:
    """In two stages; then nothing is left to launch, and nothing runs twice."""
    plan = plan_of(store)
    reported: list[Launched] = []
    launched = run_study(plan, launcher, Options(jobs=3), reported.append)
    assert reported == launched
    assert [found.kind for found in launched] == ["packing"] * 3 + ["run"] * 6
    assert {found.state for found in launched} == {"complete"}
    for run in plan.runs:
        assert (store / RUNS / run.inputs.run_id / PROVENANCE_FILE).is_file()
    again = plan_of(store)
    assert {run.state for run in again.runs} == {"done"}
    assert run_study(again, launcher, Options()) == []


@pytest.mark.req("APP-30", "EXP-10")
def test_a_start_is_told_once_the_directory_can_be_read(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """Claimed, and with its inputs; what doesn't start isn't told."""
    found: list[tuple[str, bool, bool]] = []

    def starts(kind: str, name: str) -> None:
        folder = store / (PACKINGS if kind == "packing" else RUNS) / name
        held, there = (folder / CLAIM).is_dir(), (folder / INPUTS_FILE).is_file()
        found.append((kind, held, there))

    ends(monkeypatch, "step-limit", "packing")
    launcher.starts = starts
    launched = run_study(plan_of(store), launcher, Options())
    assert states(launched, "run") == ["waiting"] * 6
    assert found == [("packing", True, True)] * 3


@pytest.mark.req("EXP-11", "EXP-10")
def test_runs_wait_for_a_failed_packing_until_it_is_retried(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """A failed packing is retried only with --retry-failed; its runs wait."""
    ends(monkeypatch, "step-limit", "packing")
    launched = run_study(plan_of(store), launcher, Options())
    assert states(launched, "packing") == ["failed"] * 3
    assert states(launched, "run") == ["waiting"] * 6
    ends(monkeypatch, "complete", "packing")
    launched = run_study(plan_of(store), launcher, Options())
    assert states(launched, "packing") == ["failed"] * 3
    assert states(launched, "run") == ["waiting"] * 6
    launched = run_study(plan_of(store), launcher, Options(retry_failed=True))
    assert {found.state for found in launched} == {"complete"}


@pytest.mark.req("EXP-11")
def test_failed_runs_are_retried_only_on_request(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """Without --retry-failed, a failed run isn't launched at all."""
    ends(monkeypatch, "exit-3", "run")
    run_study(plan_of(store), launcher, Options())
    plan = plan_of(store)
    assert {run.state for run in plan.runs} == {"failed"}
    ends(monkeypatch, "complete", "run")
    assert run_study(plan, launcher, Options()) == []
    launched = run_study(plan, launcher, Options(retry_failed=True))
    assert states(launched, "run") == ["complete"] * 6


@pytest.fixture
def changed_test(tmp_path: Path) -> Path:
    """Return a copy of the examples, with the runs' kind of test changed."""
    copied = Path(shutil.copytree(STUDIES, tmp_path / "examples"))
    script = copy_compression(copied) / "loading.py"
    script.write_text(script.read_text() + "\n# Changed.\n")
    return copied


@pytest.mark.req("EXP-7")
def test_stale_runs_run_anew_only_on_request(
    launcher: Launcher, store: Path, changed_test: Path
) -> None:
    """Into new directories, from the same packings; the stale ones stay."""
    first = plan_of(store)
    run_study(first, launcher, Options())
    plan = plan_of(store, changed_test)
    assert {run.state for run in plan.runs} == {"stale"}
    assert {packing.state for packing in plan.packings} == {"done"}
    assert run_study(plan, launcher, Options()) == []
    launched = run_study(plan, launcher, Options(rerun_stale=True))
    assert states(launched, "run") == ["complete"] * 6
    for old, new in zip(first.runs, plan.runs, strict=True):
        assert old.inputs.run_id != new.inputs.run_id
        assert (store / RUNS / old.inputs.run_id / PROVENANCE_FILE).is_file()
        assert (store / RUNS / new.inputs.run_id / PROVENANCE_FILE).is_file()


@pytest.mark.req("EXP-9", "EXP-10")
def test_at_most_n_yade_processes_run_at_once_until_stopped(
    monkeypatch: pytest.MonkeyPatch, launcher: Launcher, store: Path
) -> None:
    """With 2 jobs, 2 of the 3 packings start; stopped, none is recorded."""
    ends(monkeypatch, "hang")
    plan = plan_of(store)
    assert len(plan.packings) > JOBS
    launched: list[Launched] = []
    thread = threading.Thread(
        target=lambda: launched.extend(run_study(plan, launcher, Options(jobs=JOBS)))
    )
    thread.start()
    folders = [store / PACKINGS / p.inputs.packing_id for p in plan.packings]

    def running() -> int:
        return sum(1 for f in folders if (f / LOG_FILE).is_file() and started_yet(f))

    deadline = time.monotonic() + WAIT
    while running() < JOBS:
        assert time.monotonic() < deadline, "the stand-ins didn't start"
        time.sleep(0.05)
    time.sleep(0.5)
    assert sum(1 for folder in folders if (folder / LOG_FILE).is_file()) == JOBS
    launcher.stop()
    thread.join(WAIT)
    assert not thread.is_alive()
    assert [found.state for found in launched] == ["interrupted"] * len(plan.packings)
    for folder in folders:
        assert not (folder / CLAIM).exists()
        assert not (folder / PROVENANCE_FILE).exists()
        assert not (folder / FAILURE_FILE).exists()
