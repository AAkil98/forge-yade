# SPDX-License-Identifier: MIT
"""Launching: YADE started for one packing or run, and its end recorded.

For each packing or run, the launcher (run-directory.md §3 to §5, decision
0012):

1. claims its directory, or takes over an abandoned claim; if another
   launcher completed it meanwhile, it leaves it be;
2. sets earlier attempts aside, and writes `inputs.json`;
3. starts YADE on the entry, `sim/__main__.py`, on the inputs' threads, in
   a fresh temporary folder that is also its `HOME` and `TMPDIR`, with its
   output in `log.txt`;
4. reads how it ended, from its exit status, `outcome.json` and, for an
   abort, `log.txt` (`ending`);
5. writes `provenance.json` or `failure.json`, then tidies the directory
   and releases its claim.

When stopped (SIGINT or SIGTERM), it stops its YADE processes, records
nothing for them and releases their claims, so they're interrupted.

`run_study` launches a study's packings, then its runs (EXP-10), with at
most N YADE processes at once (EXP-9).
"""

from __future__ import annotations

import os
import re
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from typing import TYPE_CHECKING

from forge_yade.orchestration.claims import (
    ATTEMPTS,
    BROKEN,
    CHECKPOINT,
    CLAIM,
    Heartbeat,
    abandoned,
    claim,
    finish,
    release,
    set_aside,
    take_over,
)
from forge_yade.provenance.fingerprint import PACKAGE
from forge_yade.provenance.records import code, write_record
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.plugins import LOADING_FILE
from forge_yade.schemas.run_directory import (
    FAILURE_FILE,
    FORMAT,
    INPUTS_FILE,
    OUTCOME_FILE,
    PACKING_FILE,
    PROVENANCE_FILE,
    SERIES_FILE,
    Failure,
    Outcome,
    PackingInputs,
    PackingProvenance,
    PackingRead,
    RunInputs,
    RunProvenance,
    RunTiming,
    Stopped,
    Timing,
    read,
)
from forge_yade.store.directories import PACKINGS, RUNS, checksum, packing_state

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence
    from pathlib import Path

    from forge_yade.orchestration.plan import Plan, PlannedPacking, PlannedRun
    from forge_yade.schemas.events import Kind, State
    from forge_yade.schemas.plugins import KindOfTest
    from forge_yade.schemas.run_directory import Code, Machine

ENTRY = PACKAGE / "sim" / "__main__.py"
"""The entry YADE starts (decision 0012)."""

LOG_FILE = "log.txt"
"""YADE's standard output and error, in the packing or run directory."""

NOT_OUTPUTS = frozenset(
    {
        INPUTS_FILE,
        LOG_FILE,
        OUTCOME_FILE,
        PROVENANCE_FILE,
        FAILURE_FILE,
        CHECKPOINT,
        ATTEMPTS,
        CLAIM,
    }
)
"""What a directory holds besides its outputs (run-directory.md §1)."""

NAN_CHECK = re.compile(r"Verification `!(?:\w+::)*is(?:nan|inf)\(")
"""YADE's failed check of a value for NaN or infinity, before it aborts.

YADE 2026.1.0 prints "Verification `!math::isnan(sigmaN)' failed!" when
CPM's contact law gets a NaN (tests/simulation/test_entry.py)."""

_COLOURS = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
"""ANSI colour codes, which YADE 2026.1.0 puts around the failed check's
line in its log."""
_VERSION = re.compile(r"Yade version: (\S+)")
_TAIL = 1 << 16

STATES: tuple[State, ...] = (
    "complete",
    "done",
    "failed",
    "waiting",
    "held",
    "interrupted",
)
"""Every way a launch can end, in the order reports list them."""


@dataclass(frozen=True)
class Launched:
    """A packing or run, once launched."""

    kind: Kind
    """What it is."""

    id: str
    """Its packing or run ID."""

    state: State
    """How the launch ended."""

    failure: Stopped | None = None
    """Why it failed, if it did."""


def ending(
    status: int, outcome: Outcome | None, log: str, missing: Sequence[str]
) -> Outcome | Stopped:
    """Return the outcome if the simulation ran to its end, or else why it failed.

    `status` is YADE's return code, negative for a signal; `outcome`, its
    `outcome.json`, if it wrote one; `log`, the end of its `log.txt`; and
    `missing`, the outputs that should be there and aren't (decision 0012).
    """
    if status == 0 and outcome is not None and outcome.failure is None and not missing:
        return outcome
    if status == 1 and outcome is not None and outcome.failure is not None:
        return outcome.failure
    text = _COLOURS.sub("", log)
    if status == -signal.SIGABRT and outcome is None:
        found = NAN_CHECK.search(text)
        if found is not None:
            start = text.rfind("\n", 0, found.start()) + 1
            end = text.find("\n", found.end())
            line = text[start : end if end >= 0 else None].strip()
            message = f"values became NaN or infinite, and YADE aborted: {line}"
            return Stopped(reason="non-finite", message=message)
    if outcome is None:
        problem = f"without writing {OUTCOME_FILE}"
    elif outcome.failure is not None:
        problem = f"and its outcome says it failed: {outcome.failure.message}"
    elif status == 0:
        problem = f"without its outputs: {', '.join(missing)}"
    else:
        problem = "and its outcome says it ran to its end"
    message = f"YADE {_status(status)} {problem}"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines:
        message += f"; the log's last line: {lines[-1]}"
    return Stopped(reason="error", message=message)


def _status(status: int) -> str:
    """Describe a return code: an exit status, or the signal that killed YADE."""
    if status >= 0:
        return f"exited with {status}"
    try:
        name = signal.Signals(-status).name
    except ValueError:
        name = f"signal {-status}"
    return f"was killed by {name}"


@dataclass(frozen=True)
class Launch:
    """One packing or run to launch."""

    kind: Kind
    """What it is."""

    id: str
    """Its packing or run ID, which names its directory."""

    directory: Path
    """Its directory in the data store."""

    inputs: PackingInputs | RunInputs
    """Its inputs, written into its directory once claimed."""

    threads: int
    """The threads YADE runs on: the inputs' numerical settings' (REPRO-5)."""

    arguments: tuple[str, ...]
    """The entry's arguments (decision 0012)."""

    output: str
    """The output it must leave: `packing.npz` or `series.csv`."""

    def ended(self, state: State, failure: Stopped | None = None) -> Launched:
        """Return how the launch ended."""
        return Launched(self.kind, self.id, state, failure)


@dataclass(frozen=True)
class Ran:
    """What one YADE process did, as the launcher measured it (REPRO-7)."""

    code: Code
    """The code, measured just before YADE started."""

    started: datetime
    """When YADE started."""

    ended: datetime
    """When it ended."""

    duration: float
    """Seconds from start to end, by a clock that only moves forward."""

    status: int
    """Its return code: negative for the signal that killed it."""

    attempts: int
    """Earlier attempts, set aside in `attempts/`."""


type Provenance = Callable[
    [Ran, Outcome, dict[str, str]], PackingProvenance | RunProvenance
]
"""Builds a complete directory's `provenance.json`."""


class Launcher:
    """Starts YADE for packings and runs of one data store, and records their ends.

    One launcher serves one `forge run`: it measures the machine once, and
    can be stopped from a signal handler while its launches go on in other
    threads.
    """

    def __init__(
        self,
        store: Path,
        repo: Path,
        machine: Machine,
        heartbeat: Heartbeat,
        *,
        yade: Sequence[str] = ("yade",),
    ) -> None:
        """Make a launcher for `store`, recording the code of `repo` (REPRO-9).

        `yade` is the command that starts YADE: the tests' stand-in replaces it.
        """
        self._store = store
        self._repo = repo
        self._machine = machine
        self._heartbeat = heartbeat
        self._yade = tuple(yade)
        self.starts: Callable[[Kind, str], None] | None = None
        """Told the kind and the ID of each packing and run as YADE is about to
        start on it, from the thread that it's launched in."""
        self._stop = threading.Event()
        self._live: set[subprocess.Popen[bytes]] = set()
        self._lock = threading.Lock()
        self._version: str | None = None
        self._version_lock = threading.Lock()

    @property
    def stopped(self) -> bool:
        """Whether the launcher was stopped."""
        return self._stop.is_set()

    def stop(self) -> None:
        """Stop launching, and stop the YADE processes running (decision 0012)."""
        self._stop.set()
        with self._lock:
            for process in self._live:
                _terminate(process)

    def packing(self, inputs: PackingInputs, *, retry: bool = False) -> Launched:
        """Make a packing; `retry` allows one whose last attempt failed."""
        directory = self._store / PACKINGS / inputs.packing_id
        launch = Launch(
            kind="packing",
            id=inputs.packing_id,
            directory=directory,
            inputs=inputs,
            threads=inputs.identity.recipe.method.numerics.threads,
            arguments=("packing", str(directory)),
            output=PACKING_FILE,
        )

        def provenance(
            ran: Ran, outcome: Outcome, outputs: dict[str, str]
        ) -> PackingProvenance:
            return PackingProvenance(
                format=FORMAT,
                packing_id=inputs.packing_id,
                inputs=inputs,
                code=ran.code,
                yade_version=outcome.yade_version,
                machine=self._machine,
                timing=Timing(
                    started=ran.started,
                    ended=ran.ended,
                    duration=ran.duration,
                    exit_status=ran.status,
                ),
                outputs=outputs,
            )

        return self._launch(launch, provenance, retry=retry)

    def run(
        self, inputs: RunInputs, kind: KindOfTest, *, retry: bool = False
    ) -> Launched:
        """Carry out a run of this kind of test; `retry`, as for packings.

        A run whose packing isn't complete waits. The run's provenance records
        the packing it read, by ID and by the checksum in the packing's own
        provenance, which the run checked the bytes against (decision 0012).
        """
        identity = inputs.identity
        if packing_state(self._store, identity.packing_id) != "complete":
            return Launched("run", inputs.run_id, "waiting")
        packing = self._store / PACKINGS / identity.packing_id
        sha256 = read(packing / PROVENANCE_FILE, PackingProvenance).outputs[
            PACKING_FILE
        ]
        directory = self._store / RUNS / inputs.run_id
        launch = Launch(
            kind="run",
            id=inputs.run_id,
            directory=directory,
            inputs=inputs,
            threads=identity.numerics.threads,
            arguments=(
                *("run", str(directory), str(packing)),
                *(str(kind.folder / LOADING_FILE), ",".join(kind.about.measures)),
            ),
            output=SERIES_FILE,
        )

        def provenance(
            ran: Ran, outcome: Outcome, outputs: dict[str, str]
        ) -> RunProvenance:
            return RunProvenance(
                format=FORMAT,
                run_id=inputs.run_id,
                inputs=inputs,
                code=ran.code,
                yade_version=outcome.yade_version,
                machine=self._machine,
                timing=RunTiming(
                    started=ran.started,
                    ended=ran.ended,
                    duration=ran.duration,
                    exit_status=ran.status,
                    steps=outcome.steps,
                ),
                packing=PackingRead(packing_id=identity.packing_id, sha256=sha256),
                outputs=outputs,
                attempts=ran.attempts,
                resumed=False,
            )

        return self._launch(launch, provenance, retry=retry)

    def _launch(
        self, launch: Launch, provenance: Provenance, *, retry: bool
    ) -> Launched:
        """Claim, carry out and record one packing or run (run-directory.md §3-§5)."""
        if self.stopped:
            return launch.ended("interrupted")
        commit = code(self._repo)
        directory = launch.directory
        if not claim(directory):
            last = abandoned(directory)
            if last is None or not take_over(directory, last):
                return launch.ended("held")
        self._heartbeat.hold(directory)
        launched = None
        try:
            launched = self._carry_out(launch, provenance, commit, retry=retry)
        finally:
            self._heartbeat.drop(directory)
            if launched is not None and launched.state in {"complete", "done"}:
                finish(directory)
            else:
                release(directory)
        return launched

    def _carry_out(
        self, launch: Launch, provenance: Provenance, commit: Code, *, retry: bool
    ) -> Launched:
        """Carry out a packing or run whose directory we hold, and record its end."""
        directory = launch.directory
        if (directory / PROVENANCE_FILE).is_file():
            return launch.ended("done")
        if (directory / FAILURE_FILE).is_file() and not retry:
            failed = read(directory / FAILURE_FILE, Failure)
            return launch.ended("failed", _stopped(failed))
        attempts = set_aside(directory)
        write_record(directory / INPUTS_FILE, launch.inputs)
        if self.starts is not None:
            self.starts(launch.kind, launch.id)
        ran = self._start(launch, commit, attempts)
        outcome, end = self._read_end(launch, ran)
        if isinstance(end, Outcome):
            record = provenance(ran, end, outputs(directory))
            write_record(directory / PROVENANCE_FILE, record)
            return launch.ended("complete")
        if self.stopped:
            return launch.ended("interrupted")
        version = outcome.yade_version if outcome is not None else self.yade_version()
        failure = Failure(
            format=FORMAT,
            reason=end.reason,
            message=end.message,
            step=end.step,
            started=ran.started,
            ended=ran.ended,
            code=ran.code,
            yade_version=version,
            machine=self._machine,
        )
        write_record(directory / FAILURE_FILE, failure)
        return launch.ended("failed", end)

    def _start(self, launch: Launch, commit: Code, attempts: int) -> Ran:
        """Start YADE on the entry, wait for it to end, and return what it did.

        YADE runs in a session of its own, so a terminal's Ctrl-C reaches
        forge run and not YADE. Otherwise YADE could die before forge run
        stops it, and the run be recorded as failed, not interrupted
        (decision 0012).
        """
        command = [
            *self._yade,
            f"-j{launch.threads}",
            "-n",
            "-x",
            str(ENTRY),
            *launch.arguments,
        ]
        home = tempfile.mkdtemp(prefix="forge-yade-")
        env = os.environ | {
            "HOME": home,
            "TMPDIR": home,
            "OMP_NUM_THREADS": str(launch.threads),
        }
        try:
            with (launch.directory / LOG_FILE).open("xb") as log:
                started, clock = datetime.now(UTC), time.monotonic()
                process = subprocess.Popen(  # noqa: S603 - forge's own command
                    command,
                    cwd=home,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                with self._lock:
                    self._live.add(process)
                    if self.stopped:
                        _terminate(process)
                try:
                    status = process.wait()
                finally:
                    with self._lock:
                        self._live.discard(process)
                duration, ended = time.monotonic() - clock, datetime.now(UTC)
        finally:
            shutil.rmtree(home, ignore_errors=True)
        return Ran(commit, started, ended, duration, status, attempts)

    def _read_end(
        self, launch: Launch, ran: Ran
    ) -> tuple[Outcome | None, Outcome | Stopped]:
        """Return the outcome YADE wrote, if any, and how the simulation ended."""
        directory = launch.directory
        outcome = None
        if (directory / OUTCOME_FILE).is_file():
            try:
                outcome = read(directory / OUTCOME_FILE, Outcome)
            except FormatError as error:
                message = f"{OUTCOME_FILE} can't be read: {error}"
                return None, Stopped(reason="error", message=message)
        missing = [] if (directory / launch.output).is_file() else [launch.output]
        return outcome, ending(
            ran.status, outcome, _tail(directory / LOG_FILE), missing
        )

    def yade_version(self) -> str:
        """Return the YADE version, for failures that left no outcome to say it."""
        with self._version_lock:
            if self._version is None:
                with tempfile.TemporaryDirectory(prefix="forge-yade-") as home:
                    done = subprocess.run(  # noqa: S603 - forge's own command
                        [*self._yade, "--version"],
                        cwd=home,
                        env=os.environ | {"HOME": home, "TMPDIR": home},
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                found = _VERSION.search(done.stdout + done.stderr)
                self._version = (
                    found.group(1)
                    if found is not None
                    else f"unknown: yade --version {_status(done.returncode)}"
                )
            return self._version


@dataclass(frozen=True)
class Options:
    """What `forge run` launches, and how many at once (decision 0012)."""

    jobs: int = 1
    """At most this many YADE processes at once (EXP-9)."""

    retry_failed: bool = False
    """Also retry failed packings and runs (EXP-11)."""

    rerun_stale: bool = False
    """Also run the current code's version of stale runs (EXP-7)."""


def chosen(
    plan: Plan, options: Options
) -> tuple[list[PlannedPacking], list[PlannedRun]]:
    """Return what `run_study` launches: some of a study's packings, then runs.

    The runs are the plan's new ones, and its failed or stale ones as
    `options` say. The packings are those they need that aren't done.
    """
    wanted = {"new"}
    if options.retry_failed:
        wanted.add("failed")
    if options.rerun_stale:
        wanted.add("stale")
    runs = [run for run in plan.runs if run.state in wanted]
    needed = {run.inputs.identity.packing_id for run in runs}
    packings = [
        packing
        for packing in plan.packings
        if packing.inputs.packing_id in needed and packing.state != "done"
    ]
    return packings, runs


def run_study(
    plan: Plan,
    launcher: Launcher,
    options: Options,
    report: Callable[[Launched], None] | None = None,
) -> list[Launched]:
    """Make the packings a study's runs need, then the runs (EXP-9, EXP-10).

    They're those that `chosen` gives. Stale runs go into new directories
    (EXP-7). A failed packing is retried only with the failed runs, and until
    then its runs wait. `report` is told of each packing and run as it ends.
    Returns how each ended, in the order they did; once the launcher is
    stopped, no more are launched.
    """
    packings, runs = chosen(plan, options)
    retry = options.retry_failed
    launched = _all(
        options.jobs,
        [partial(launcher.packing, p.inputs, retry=retry) for p in packings],
        report,
    )
    if launcher.stopped:
        return launched
    return launched + _all(
        options.jobs,
        [partial(launcher.run, r.inputs, r.kind, retry=retry) for r in runs],
        report,
    )


def _all(
    jobs: int,
    launches: Sequence[Callable[[], Launched]],
    report: Callable[[Launched], None] | None,
) -> list[Launched]:
    """Launch each, `jobs` at a time; return how each ended, in the order they did."""
    ended = []
    with ThreadPoolExecutor(max_workers=jobs, thread_name_prefix="launch") as pool:
        for future in as_completed(pool.submit(launch) for launch in launches):
            launched = future.result()
            ended.append(launched)
            if report is not None:
                report(launched)
    return ended


def outputs(directory: Path) -> dict[str, str]:
    """Return the checksum of each of the directory's outputs, by path (REPRO-4)."""
    found = {}
    for path in sorted(directory.rglob("*")):
        relative = path.relative_to(directory)
        top = relative.parts[0]
        if top in NOT_OUTPUTS or top.startswith(BROKEN) or not path.is_file():
            continue
        found[relative.as_posix()] = checksum(path)
    return found


def _stopped(failure: Failure) -> Stopped:
    """Return why an earlier attempt failed, from its `failure.json`."""
    return Stopped(reason=failure.reason, message=failure.message, step=failure.step)


def _tail(path: Path) -> str:
    """Return the end of a log, as text."""
    try:
        with path.open("rb") as file:
            file.seek(max(0, file.seek(0, os.SEEK_END) - _TAIL))
            return file.read().decode("utf-8", errors="replace")
    except FileNotFoundError:
        return ""


def _terminate(process: subprocess.Popen[bytes]) -> None:
    """Stop a YADE process and anything it started: its own session (SIGTERM)."""
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
