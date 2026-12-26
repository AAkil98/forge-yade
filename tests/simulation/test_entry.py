# SPDX-License-Identifier: MIT
"""Simulation tests of the entry YADE starts (src/forge_yade/sim/__main__.py).

Each test starts YADE in a process of its own, as the launcher will
(decision 0012): on one thread, in an empty working folder, with its output
in the directory's log.txt. The runs' protocol settings are made up so that
each takes seconds.

The packing is the example's in a 40 mm cube, about 540 spheres. In a 20 mm
cube, about 70, the platens lost contact with the specimen within 201 steps
on amd64 and not on arm64, and the stress of 0 ended the test (probe of
2026-12-20).
"""

from __future__ import annotations

import shutil
import signal
import subprocess
from pathlib import Path

import pytest
from yade import config

from forge_yade import sim
from forge_yade.orchestration.launch import NAN_CHECK
from forge_yade.schemas.run_directory import (
    INPUTS_FILE,
    OUTCOME_FILE,
    PACKING_FILE,
    SERIES_FILE,
    SNAPSHOTS,
    Outcome,
    read,
)
from forge_yade.sim.__main__ import USAGE_ERROR
from forge_yade.sim.packing import generate
from forge_yade.sim.run import run
from tests.simulation.examples import (
    LOADING,
    MEASURES,
    complete,
    packing_directory,
    run_directory,
)

SIDE = 0.04
"""The packing's cube, in metres: big enough for both architectures (above)."""

ENTRY = Path(sim.__file__).with_name("__main__.py")
LOG = "log.txt"
TEST = (LOADING, ",".join(MEASURES))
"""The entry's last two arguments for a run: its kind of test (decision 0032)."""

FAST = {"strain_rate": -1.0, "stop_strain": -2e-3}
"""Made-up protocol settings for a test that stops at a small strain."""

LIMIT = 301
"""A step limit, with rows at steps 1, 101, 201 and 301."""

ENDLESS = {"stop_strain": -0.5, "stop_after_peak": 1e-12, "max_steps": LIMIT}
"""Made-up protocol settings that only the step limit ends: 301 steps
compress the specimen by about 1e-5, far from the stop strain.
"""

BLOW_UP = {
    "strain_rate": -1e4,
    "stop_strain": -1e9,
    "stop_after_peak": 1e-12,
    "record_every": 50_000,
    "max_steps": 100_000,
}
"""Made-up protocol settings under which CPM blows up.

The platens move far faster than in any test, and the stops are checked
only every 50,000 steps, so nothing ends the test before the contacts'
forces become NaN. Found by a probe on 2026-12-20, in about 4 s.
"""


def start(directory: Path, *arguments: str | Path, work: Path) -> int:
    """Start the entry in YADE with `arguments`, and return its return code.

    Its output goes to the directory's log.txt, and its working folder is
    `work`, as the launcher will have them.
    """
    yade = shutil.which("yade")
    assert yade is not None
    work.mkdir(exist_ok=True)
    command = [yade, "-j1", "-n", "-x", ENTRY, *arguments]
    with (directory / LOG).open("wb") as log:
        done = subprocess.run(  # noqa: S603 - the tests' own command
            command, stdout=log, stderr=subprocess.STDOUT, cwd=work, check=False
        )
    return done.returncode


def outcome(directory: Path) -> Outcome:
    """Return the outcome the entry wrote into `directory`."""
    return read(directory / OUTCOME_FILE, Outcome)


@pytest.fixture(scope="module")
def packing(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a complete packing directory: the example's, made in this process."""
    directory = packing_directory(tmp_path_factory.mktemp("packings"), box=SIDE)
    generate(directory)
    return complete(directory)


@pytest.mark.req("REPRO-7", "REPRO-10", "ARCH-2")
def test_the_entry_makes_a_packing_and_says_how_it_ended(
    packing: Path, tmp_path: Path
) -> None:
    """The same bytes as in this process, then the outcome: no failure (R2)."""
    directory = packing_directory(tmp_path, box=SIDE)
    status = start(directory, "packing", directory, work=tmp_path / "work")
    assert status == 0, (directory / LOG).read_text(encoding="utf-8")
    found = outcome(directory)
    assert (found.yade_version, found.failure) == (config.version, None)
    assert found.steps > 0
    files = {path.name for path in directory.iterdir()}
    assert files == {INPUTS_FILE, PACKING_FILE, OUTCOME_FILE, LOG}
    made = (directory / PACKING_FILE).read_bytes()
    assert made == (packing / PACKING_FILE).read_bytes()
    assert not any((tmp_path / "work").iterdir())


def last_step(directory: Path) -> int:
    """Return the step of the last row of the run's series."""
    lines = (directory / SERIES_FILE).read_text(encoding="utf-8").splitlines()
    return int(lines[-1].split(",")[0])


@pytest.mark.req("REPRO-7", "REPRO-10", "ARCH-2")
def test_the_entry_carries_out_a_run_and_says_how_far_it_went(
    packing: Path, tmp_path: Path
) -> None:
    """Its outcome's steps are its series' last; its series, this process's (R2)."""
    directory = run_directory(tmp_path / "runs", packing, protocol=FAST)
    status = start(directory, "run", directory, packing, *TEST, work=tmp_path / "work")
    assert status == 0, (directory / LOG).read_text(encoding="utf-8")
    found = outcome(directory)
    assert (found.yade_version, found.failure) == (config.version, None)
    assert found.steps == last_step(directory)
    files = {path.name for path in directory.iterdir()}
    assert files == {INPUTS_FILE, SERIES_FILE, SNAPSHOTS, OUTCOME_FILE, LOG}
    here = run_directory(tmp_path / "here", packing, protocol=FAST)
    run(here, packing, LOADING, MEASURES)
    series = (directory / SERIES_FILE).read_bytes()
    assert series == (here / SERIES_FILE).read_bytes()
    assert not any((tmp_path / "work").iterdir())


@pytest.mark.req("EXP-11")
def test_a_run_that_reaches_its_step_limit_exits_with_its_failure(
    packing: Path, tmp_path: Path
) -> None:
    """The outcome holds the reason and the step, and the status is 1."""
    directory = run_directory(tmp_path / "runs", packing, protocol=ENDLESS)
    status = start(directory, "run", directory, packing, *TEST, work=tmp_path / "work")
    assert status == 1, (directory / LOG).read_text(encoding="utf-8")
    found = outcome(directory)
    assert found.failure is not None
    assert (found.failure.reason, found.failure.step) == ("step-limit", LIMIT)
    assert found.steps == LIMIT == last_step(directory)
    assert "max_steps" in found.failure.message


@pytest.mark.req("EXP-11")
def test_a_blow_up_aborts_yade_and_leaves_its_reason_in_the_log(
    packing: Path, tmp_path: Path
) -> None:
    """No outcome: YADE aborts before the entry can write one (decision 0012)."""
    directory = run_directory(tmp_path / "runs", packing, protocol=BLOW_UP)
    status = start(directory, "run", directory, packing, *TEST, work=tmp_path / "work")
    log = (directory / LOG).read_text(encoding="utf-8", errors="replace")
    assert status == -signal.SIGABRT, log
    assert not (directory / OUTCOME_FILE).exists()
    assert NAN_CHECK.search(log), log


@pytest.mark.req("EXP-11")
def test_a_run_whose_packing_cant_be_trusted_exits_with_its_failure(
    packing: Path, tmp_path: Path
) -> None:
    """A failure before the first step is an error, with no step (EXP-11)."""
    copy = shutil.copytree(packing, tmp_path / packing.name)
    (copy / PACKING_FILE).write_bytes(b"")
    directory = run_directory(tmp_path / "runs", copy, protocol=FAST)
    status = start(directory, "run", directory, copy, *TEST, work=tmp_path / "work")
    assert status == 1, (directory / LOG).read_text(encoding="utf-8")
    found = outcome(directory)
    assert found.failure is not None
    assert (found.failure.reason, found.failure.step) == ("error", None)
    assert found.steps == 0
    assert not (directory / SERIES_FILE).exists()


@pytest.mark.req("EXP-11")
def test_arguments_the_entry_cant_use_end_it_without_an_outcome(
    tmp_path: Path,
) -> None:
    """The launcher records that as an error, from the status alone."""
    status = start(tmp_path, "runs", tmp_path, work=tmp_path / "work")
    assert status == USAGE_ERROR
    assert not (tmp_path / OUTCOME_FILE).exists()
    assert "usage:" in (tmp_path / LOG).read_text(encoding="utf-8")
