# SPDX-License-Identifier: MIT
"""The forge commands: parsing them, and running them (§5.2).

The forge entry script starts a container and runs this module in it, with
the script's arguments unchanged (docs/interfaces/host.md §4). Exit codes are
the Commands interface's (§5.5): 0 success, 1 failure, 2 usage error.
"""

from __future__ import annotations

import argparse
import csv
import os
import shutil
import signal
import subprocess
import sys
import sysconfig
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import partial
from io import StringIO
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from forge_yade.analysis.comparison import (
    Compared,
    compare_metrics,
    margins,
    replicates,
    shortages,
)
from forge_yade.analysis.results import (
    PlannedStudy,
    PlannedVariation,
    ResultsError,
    build_results,
    results_metrics,
    run_metrics,
)
from forge_yade.config.files import ConfigError
from forge_yade.config.labels import labels
from forge_yade.config.paper import PAPERS, check_paper_name, load_paper
from forge_yade.config.study import check_name, load_study
from forge_yade.exhibits.build import Paper, build_exhibits
from forge_yade.exhibits.builders import Cited, ExhibitError
from forge_yade.orchestration import launch
from forge_yade.orchestration.claims import Heartbeat
from forge_yade.orchestration.launch import (
    Launcher,
    Options,
    chosen,
    run_study,
)
from forge_yade.orchestration.plan import (
    STATES,
    PlanError,
    defined_runs,
    make_plan,
    with_times,
)
from forge_yade.provenance.fingerprint import PACKAGE, analysis_fingerprint
from forge_yade.provenance.records import ProvenanceError, code, machine
from forge_yade.publishing.check import (
    CurrentStudy,
    built_exhibits,
    check_exhibits,
    check_manuscript,
)
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.events import FORMAT, ChosenRun, Ended, Planned, Started
from forge_yade.schemas.paper import EXHIBITS
from forge_yade.schemas.plan import FORMAT as PLAN_FORMAT
from forge_yade.schemas.plan import PackingAnswer, PlanAnswer, RunAnswer
from forge_yade.schemas.results import STATISTICS_FILE
from forge_yade.schemas.study_results import FORMAT as RESULTS_FORMAT
from forge_yade.schemas.study_results import (
    ResultsAnswer,
    RunResults,
    VariationResults,
)
from forge_yade.store.directories import RESULTS, DirectoryError
from forge_yade.store.layout import StoreError, init_store, open_store
from forge_yade.store.readers import ResultsReader

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
    from types import FrameType

    from forge_yade.analysis.agreement import Interval, Values
    from forge_yade.config.study import Study
    from forge_yade.orchestration.launch import Launched
    from forge_yade.orchestration.plan import Plan
    from forge_yade.schemas.base import Model
    from forge_yade.schemas.events import Event, Kind
    from forge_yade.schemas.results import ResultsIdentity
    from forge_yade.schemas.run_directory import RunInputs

Tier = Literal["quick", "full"]
"""A test tier that `forge test` runs (QUAL-5)."""

# The package lives in the repo's src/ folder, never in the image (ENV-2).
REPO = Path(__file__).resolve().parents[2]

# The images' marker files (REPRO-1, host.md §2).
MARKERS = Path("/etc/forge-yade")

# No file in git may be this large or larger (QUAL-7, DATA-1).
MAX_FILE_BYTES = 1_000_000

# The most processes that tests are split over. On the Mac, more take as long:
# for the plain tests, twelve took 19.8 s, six 20.6 s and four 24.6 s, on 12 CPUs.
MAX_PARTS = 6

# The data store, as messages name it: the container sees it only at its
# mount point, not at its path on the host (data-store.md §4).
STORE_SHOWN = "FORGE_DATA_STORE's folder"

# Where the forge script mounts the folder that `forge compare --against`
# names (host.md §3); messages show the path as it was typed.
AGAINST = Path("/forge/against")

# How many hex digits of an ID `forge plan` shows; --json shows them whole.
SHORT_ID = 12

# The command that starts YADE (decision 0012); the tests replace it.
YADE: tuple[str, ...] = ("yade",)

# The signals that stop `forge run` (decision 0012).
STOPPING = (signal.SIGINT, signal.SIGTERM)

# Held while an event of `forge run --json` is printed: starts and ends come
# from different threads.
_TELLING = threading.Lock()

# What `forge run` can't do without, reported as a failure, not a traceback.
RUN_ERRORS = (
    StoreError,
    ConfigError,
    DirectoryError,
    PlanError,
    ProvenanceError,
    FormatError,
)


# What `forge results` can't do without, reported as a failure.
RESULTS_ERRORS = (
    StoreError,
    ConfigError,
    DirectoryError,
    PlanError,
    ProvenanceError,
    ResultsError,
)

# What `forge paper build` can't do without: a study's results, among others.
PAPER_ERRORS = (*RESULTS_ERRORS, ExhibitError)

# What `forge paper check` can't do without; it reads no data store.
CHECK_ERRORS = (ConfigError, PlanError, ProvenanceError, FormatError, ResultsError)


class RefusedError(Exception):
    """forge won't run a command here; the message says why."""


def main(argv: Sequence[str] | None = None) -> int:
    """Run one forge command, and return its exit code."""
    args = parser().parse_args(argv)
    try:
        check_environment()
        command: Callable[[argparse.Namespace], int] = args.command
        return command(args)
    except RefusedError as refusal:
        print(f"forge: {refusal}", file=sys.stderr)
        return 1


def parser() -> argparse.ArgumentParser:
    """Return the parser of every forge command."""
    forge = argparse.ArgumentParser(
        prog="forge",
        description="Numerical experiments on material specimens with YADE.",
    )
    commands = forge.add_subparsers(title="commands", metavar="command", required=True)

    check = commands.add_parser(
        "check",
        help="check a study's configs",
        description=(
            "Check a study's config and the catalog entries it uses, then each of"
            " its variations, once its values are set (EXP-1, ARCH-5)."
            " Every problem found is listed."
        ),
    )
    check.add_argument(
        "study", type=study_name, help="the study's name: its folder in studies/"
    )
    check.set_defaults(command=run_check)

    plan = commands.add_parser(
        "plan",
        help="list a study's runs as new, done, stale or failed",
        description=(
            "Turn a study into its packings and runs, with every input resolved,"
            " and list each as new, done, stale or failed (EXP-5, EXP-7)."
            " Nothing runs, and nothing is written."
        ),
    )
    plan.add_argument(
        "study", type=study_name, help="the study's name: its folder in studies/"
    )
    plan.add_argument(
        "--json",
        action="store_true",
        help=(
            "print one JSON document instead of the table: each packing's and"
            " run's state, how long it should take, and its inputs as the"
            " launcher will write them (docs/interfaces/commands.md)"
        ),
    )
    plan.set_defaults(command=run_plan)

    run = commands.add_parser(
        "run",
        help="make a study's packings and runs on this machine",
        description=(
            "Plan a study, then make the packings its runs need, then the runs,"
            " in the environment image (EXP-9, EXP-10, decision 0012). Only new"
            " runs run, unless told otherwise. A run whose packing failed waits"
            " for --retry-failed. Exits with 1 while any of the study's packings"
            " or runs has failed."
        ),
    )
    run.add_argument(
        "study", type=study_name, help="the study's name: its folder in studies/"
    )
    run.add_argument(
        "--jobs",
        type=jobs,
        default=1,
        metavar="N",
        help="run at most N YADE processes at once (EXP-9); 1 by default",
    )
    run.add_argument(
        "--retry-failed",
        action="store_true",
        help="also retry failed packings and runs, keeping their attempts (EXP-11)",
    )
    run.add_argument(
        "--rerun-stale",
        action="store_true",
        help="also run the current code's version of stale runs (EXP-7)",
    )
    run.add_argument(
        "--json",
        action="store_true",
        help=(
            "print one JSON document a line instead of the text: what will be"
            " launched, then each start and each end as it happens"
            " (docs/interfaces/commands.md)"
        ),
    )
    run.set_defaults(command=run_run)

    results = commands.add_parser(
        "results",
        help="compute a study's metrics and statistics",
        description=(
            "Compute each complete run's metrics, and each variation's statistics"
            " across its replicates, into results/<study>/<results-id>/ in the"
            " data store (DATA-7, decision 0013). Nothing runs: results come only"
            " from the study's complete runs, and results already there are left"
            " as they are."
        ),
    )
    results.add_argument(
        "study", type=study_name, help="the study's name: its folder in studies/"
    )
    results.add_argument(
        "--json",
        action="store_true",
        help=(
            "print one JSON document instead of the text: each run's results, each"
            " variation's mean and deviation, and the runs that aren't in them"
            " (docs/interfaces/commands.md)"
        ),
    )
    results.set_defaults(command=run_results)

    compare = commands.add_parser(
        "compare",
        help="test whether a study's results agree with another set",
        description=(
            "Test whether each of a study's key metrics agrees with another set of"
            " its results, such as another machine's, within its margin (REPRO-6,"
            " decision 0021). The study's side comes from its complete runs in the"
            " data store. Nothing is written. Exits with 1 unless every key metric"
            " agrees; too few runs count as not agreeing."
        ),
        # The forge script looks for --against in full, to mount its folder.
        allow_abbrev=False,
    )
    compare.add_argument(
        "study", type=study_name, help="the study's name: its folder in studies/"
    )
    compare.add_argument(
        "--against",
        required=True,
        metavar="FOLDER",
        help=(
            "the other set: a results folder, results/<study>/<results-id>/ in a"
            " data store, anywhere on this machine"
        ),
    )
    compare.set_defaults(command=run_compare)

    paper = commands.add_parser(
        "paper",
        help="build a paper, or check it",
        description="Papers: their exhibits, and the manuscripts that show them.",
    )
    actions = paper.add_subparsers(title="actions", metavar="action", required=True)
    build = actions.add_parser(
        "build",
        help="rebuild a paper's exhibits, then its manuscript",
        description=(
            "Rebuild every exhibit of a paper from its studies' runs, into"
            " papers/<paper>/exhibits/; the forge script then compiles the"
            " manuscript into papers/<paper>/build/ (PAPER-7, decision 0018)."
            " The studies must be complete, with no stale run, and all code"
            " committed. Results that aren't there yet are computed."
        ),
    )
    build.add_argument(
        "paper", type=paper_name, help="the paper's name: its folder in papers/"
    )
    build.set_defaults(command=run_paper_build)
    checked = actions.add_parser(
        "check",
        help="find stale or edited exhibits, and typed numbers",
        description=(
            "Report a paper's exhibits that are stale or were edited by hand, and"
            " the numbers with units typed into its manuscript, which may be"
            " copied results, unless paper.toml allows them (PAPER-8). Nothing is"
            " changed, and no data store is needed (decision 0020)."
        ),
    )
    checked.add_argument(
        "paper", type=paper_name, help="the paper's name: its folder in papers/"
    )
    checked.set_defaults(command=run_paper_check)

    store = commands.add_parser(
        "store",
        help="make this machine's data store",
        description="Data stores: the folders where packings, runs and results live.",
    )
    actions = store.add_subparsers(title="actions", metavar="action", required=True)
    init = actions.add_parser(
        "init",
        help="make the data store, in an empty folder",
        description=(
            "Make a data store in the folder that FORGE_DATA_STORE names, which"
            " must be empty apart from hidden entries (DATA-15,"
            " docs/interfaces/data-store.md). On a data store, change nothing."
        ),
    )
    init.set_defaults(command=run_store_init)

    test = commands.add_parser(
        "test",
        help="run the code checks and tests",
        description=(
            "Run the code checks and tests of a tier (QUAL-5), in the dev image."
            " Every check runs, and the command fails if any of them did."
            " `./forge test --integration` is the integration tier: it tests the"
            " forge script with the real container runtime, on the host."
        ),
    )
    test.add_argument(
        "--quick",
        action="store_true",
        help="the quick tier, run before each commit; the default is the full tier",
    )
    test.set_defaults(command=run_tests)
    return forge


def check_environment() -> None:
    """Refuse to run anywhere but in the pinned environment (REPRO-1)."""
    marker = MARKERS / "environment"
    if not marker.is_file():
        message = f"not in the environment image: {marker} is missing"
        raise RefusedError(message)
    if not os.environ.get("FORGE_ENVIRONMENT_ID"):
        message = "no environment ID: start forge with the ./forge script"
        raise RefusedError(message)


def study_name(text: str) -> str:
    """Return a study's name from the command line; a bad one is a usage error."""
    try:
        return check_name(text)
    except ConfigError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def paper_name(text: str) -> str:
    """Return a paper's name from the command line; a bad one is a usage error."""
    try:
        return check_paper_name(text)
    except ConfigError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def jobs(text: str) -> int:
    """Return how many YADE processes may run at once; others are usage errors."""
    if not text.isdigit() or int(text) < 1:
        message = f"must be a whole number of 1 or more, not {text!r}"
        raise argparse.ArgumentTypeError(message)
    return int(text)


def run_check(args: argparse.Namespace) -> int:
    """Check a study's configs, and list every problem found (EXP-1, ARCH-5)."""
    try:
        study = load_study(REPO, args.study)
    except ConfigError as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    count = len(study.variations)
    print(f"forge: {study.name} is valid: {count} variation{'' if count == 1 else 's'}")
    return 0


def data_store() -> Path:
    """Return the data store's folder, as the forge script mounts it (DATA-2)."""
    value = os.environ.get("FORGE_DATA_STORE")
    if not value:
        message = "no data store: FORGE_DATA_STORE isn't set; start forge with ./forge"
        raise RefusedError(message)
    return Path(value)


def opened_store() -> Path:
    """Return the data store's folder, once checked to be one (DATA-15)."""
    root = data_store()
    open_store(root, STORE_SHOWN)
    return root


def run_plan(args: argparse.Namespace) -> int:
    """List a study's packings and runs, with what each needs (EXP-5, EXP-7)."""
    try:
        store = opened_store()
        study = load_study(REPO, args.study)
        plan = make_plan(study, store, os.environ["FORGE_ENVIRONMENT_ID"])
        if args.json:
            plan = with_times(plan, store, machine())
    except RUN_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    if args.json:
        print(as_json(plan_answer(study, plan)))
    else:
        print(plan_table(plan))
    for warning in too_few_runs(store, study, plan):
        print(f"forge: warning: {warning}", file=sys.stderr)
    return 0


def too_few_runs(store: Path, study: Study, plan: Plan) -> list[str]:
    """Say which key metrics need more replicates than planned (REPRO-6).

    A plan is still a plan when this can't be told: the warning says why.
    """
    try:
        planned = planned_study(study, plan)
        margin = margins(study.config.study, planned.kind)
        count = study.config.study.replicates
        short = shortages(run_metrics(store, planned), margin, count)
    except (ResultsError, DirectoryError) as error:
        return [f"can't tell whether its runs are enough: {error}"]
    return [
        f"{found.metric} scatters by {found.scatter:.1%} over"
        f" {_count(found.replicates, 'replicate')} so far, so comparing it within"
        f" {found.margin:.1%} of its value takes about {found.needed} replicates in"
        f" each set, and the study has {count} (REPRO-6)"
        for found in short
    ]


def run_compare(args: argparse.Namespace) -> int:
    """Test a study's results against another set's (REPRO-6, decision 0021)."""
    environment = os.environ["FORGE_ENVIRONMENT_ID"]
    try:
        store = opened_store()
        study = load_study(REPO, args.study)
        planned = planned_study(study, make_plan(study, store, environment))
        margin = margins(study.config.study, planned.kind)
        identity, theirs = results_metrics(AGAINST, args.against)
        check_comparable(planned, identity, args.against)
        ours = run_metrics(store, planned)
        compared = compare_metrics(ours, theirs, margin)
    except RESULTS_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    print(f"{study.name}: {_count(replicates(ours), 'replicate')} in {environment}")
    print(
        f"against {_count(replicates(theirs), 'replicate')} in {identity.environment}"
    )
    if identity.analysis != analysis_fingerprint(planned.kind):
        print("their metrics were computed by another version of the analysis code")
    print()
    print(comparison_table(compared))
    print()
    failed = [found for found in compared if found.verdict not in ("agrees", None)]
    for found in failed:
        print(f"forge: {study.name}: {_disagreement(found)}", file=sys.stderr)
    if failed:
        return 1
    print(f"forge: {study.name}: every key metric agrees within its margin")
    return 0


def check_comparable(
    planned: PlannedStudy, identity: ResultsIdentity, shown: str
) -> None:
    """Refuse results of another study, or that share runs with this one's."""
    if (planned.name, planned.kind.name) != (identity.study, identity.loading):
        message = f"{shown} holds results of {identity.study}, not {planned.name}"
        raise ResultsError(message)
    ours = {variation.name for variation in planned.variations}
    theirs = {variation.name for variation in identity.variations}
    if ours != theirs:
        message = (
            f"{shown} has other variations than {planned.name} has now:"
            f" {', '.join(sorted(ours ^ theirs))} only on one side"
        )
        raise ResultsError(message)
    runs = {run_id for variation in planned.variations for _, run_id in variation.runs}
    if shared := runs & identity.run_ids():
        message = (
            f"{shown} holds {_count(len(shared), 'run')} of this study's own, which"
            " can't show that others agree with them"
        )
        raise ResultsError(message)


def comparison_table(compared: Sequence[Compared]) -> str:
    """Return a comparison as people read it: each metric, then its variations."""
    header = ("metric", "variation", "difference", "90% interval", "margin", "")
    rows = []
    for found in compared:
        margin = "" if found.margin is None else f"{found.margin:.1%}"
        single = len(found.agreement.variations) == 1
        if not single:
            overall = found.agreement.overall
            rows.append((found.metric, "average", *_shown(overall), margin, ""))
        for name, interval in found.agreement.variations.items():
            beyond = found.margin is not None and not interval.within(found.margin)
            flag = "reaches beyond the margin" if beyond else ""
            rows.append((found.metric, name, *_shown(interval), margin, flag))
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    return "\n".join(_row(row, widths) for row in [header, *rows])


def _shown(interval: Interval) -> tuple[str, str]:
    """Return a difference and its interval, in percent of the original value."""
    return (
        f"{interval.difference:+.1%}",
        f"{interval.low:+.1%} to {interval.high:+.1%}",
    )


def _disagreement(found: Compared) -> str:
    """Say why a key metric doesn't agree: too different, or too few runs."""
    if found.verdict == "differs":
        return f"{found.metric} differs by more than its margin"
    return (
        f"{found.metric} can't be told to agree, for lack of runs: with this"
        f" scatter ({found.agreement.scatter:.1%}), it takes about {found.needed}"
        " replicates in each set"
    )


def run_run(args: argparse.Namespace) -> int:
    """Make a study's packings, then its runs, on this machine (decision 0012)."""
    if (MARKERS / "dev").is_file():
        message = (
            "forge run runs in the environment image, not the dev image, so that"
            " runs record the environment they ran in (REPRO-1, QUAL-4)"
        )
        raise RefusedError(message)
    options = Options(
        jobs=args.jobs, retry_failed=args.retry_failed, rerun_stale=args.rerun_stale
    )
    try:
        store = opened_store()
        study = load_study(REPO, args.study)
        plan = make_plan(study, store, os.environ["FORGE_ENVIRONMENT_ID"])
        with Heartbeat() as heartbeat:
            launcher = Launcher(store, REPO, machine(), heartbeat, yade=YADE)
            report: Callable[[Launched], None] = partial(_report, plan)
            with stopped_by_signals(launcher) as received:
                if args.json:
                    # Whoever reads it may ask to stop from then on.
                    _tell(planned_event(plan, options))
                    launcher.starts, report = _tell_start, _tell_end
                launched = run_study(plan, launcher, options, report)
    except RUN_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    if not args.json:
        print(run_summary(plan, launched, options))
    if received:
        return 128 + received[0]
    failed_now = any(found.state == "failed" for found in launched)
    failed_before = not options.retry_failed and any(
        run.state == "failed" for run in plan.runs
    )
    return 1 if failed_now or failed_before else 0


@contextmanager
def stopped_by_signals(launcher: Launcher) -> Iterator[list[int]]:
    """Stop the launcher on SIGINT or SIGTERM; yield the signals received.

    Its YADE processes are stopped, nothing is recorded for them and their
    claims are released, so they're interrupted (decision 0012).
    """
    received: list[int] = []

    def stop(number: int, _: FrameType | None) -> None:
        received.append(number)
        launcher.stop()

    previous = {number: signal.signal(number, stop) for number in STOPPING}
    try:
        yield received
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)


def run_results(args: argparse.Namespace) -> int:
    """Compute a study's results from its complete runs (DATA-7, decision 0013)."""
    if (MARKERS / "dev").is_file():
        message = (
            "forge results runs in the environment image, not the dev image, so"
            " that results record the environment they were computed in (REPRO-1)"
        )
        raise RefusedError(message)
    environment = os.environ["FORGE_ENVIRONMENT_ID"]
    try:
        store = opened_store()
        study = load_study(REPO, args.study)
        plan = make_plan(study, store, environment)
        planned = planned_study(study, plan)
        label = labels(study.variations)
        if args.json and not any(run.state == "done" for run in plan.runs):
            # That nothing is done yet is an answer too, for a program.
            print(as_json(results_answer(planned, plan, label)))
            return 0
        built = build_results(store, planned, environment, REPO)
        if args.json:
            answer = results_answer(planned, plan, label, store, built.results_id)
            print(as_json(answer))
            return 0
    except RESULTS_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    shown = f"results/{plan.study}/{built.results_id}"
    done = "made" if built.made else "already there, unchanged"
    print(f"forge: {shown}: {done}")
    print(f"from {built.runs} of {_count(len(plan.runs), 'planned run')}")
    missing = [run.state for run in plan.runs if run.state != "done"]
    if missing:
        print(f"left out, not complete: {_states(missing)}")
    return 0


def planned_study(study: Study, plan: Plan) -> PlannedStudy:
    """Return what a study's results are computed from, as its plan has it."""
    return _grouped(
        study, [(run.variation, run.replicate, run.inputs) for run in plan.runs]
    )


def _grouped(study: Study, runs: Sequence[tuple[str, int, RunInputs]]) -> PlannedStudy:
    """Group a study's runs by variation, in the study's order."""
    kinds = {variation.kind.name: variation.kind for variation in study.variations}
    if len(kinds) != 1:
        message = f"{study.name}'s variations must share one kind of test"
        raise ResultsError(message)
    variations = tuple(
        PlannedVariation(
            name=variation.name,
            runs=tuple(
                (replicate, inputs.run_id)
                for name, replicate, inputs in runs
                if name == variation.name
            ),
            settings=variation.protocol.settings,
            specimen=variation.packing.shape.model_dump(),
        )
        for variation in study.variations
    )
    (kind,) = kinds.values()
    return PlannedStudy(study.name, kind, variations)


def run_paper_build(args: argparse.Namespace) -> int:
    """Rebuild a paper's exhibits, if its studies allow it (PAPER-7).

    The forge script compiles the manuscript afterwards, in the TeX
    container (decision 0018).
    """
    if (MARKERS / "dev").is_file():
        message = (
            "forge paper build runs in the environment image, not the dev image,"
            " so that exhibits record the environment that built them (REPRO-1)"
        )
        raise RefusedError(message)
    environment = os.environ["FORGE_ENVIRONMENT_ID"]
    try:
        config = load_paper(REPO, args.paper)
        store = opened_store()
        studies = [load_study(REPO, name) for name in config.studies]
        plans = [make_plan(study, store, environment) for study in studies]
        # Before anything is written: results of uncommitted code would stay.
        problems = [problem for plan in plans for problem in _unready(plan)]
        if code(REPO).uncommitted:
            problems.append(
                "the repo has uncommitted changes: commit them first (REPRO-9)"
            )
        if problems:
            raise ExhibitError("\n".join(f"{args.paper}: {p}" for p in problems))
        planned = [
            planned_study(study, plan)
            for study, plan in zip(studies, plans, strict=True)
        ]
        cited = {
            study.name: Cited(
                build_results(store, study, environment, REPO).results_id, study.kind
            )
            for study in planned
        }
        paper = Paper(args.paper, REPO / PAPERS / args.paper, config)
        record = build_exhibits(paper, store, cited, environment, REPO)
    except PAPER_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    built = ", ".join(f"{e.name} ({e.kind})" for e in record.exhibits)
    print(f"forge: {PAPERS}/{args.paper}/{EXHIBITS}: {built}", flush=True)
    return 0


def run_paper_check(args: argparse.Namespace) -> int:
    """List what's wrong with a paper's exhibits and manuscript (PAPER-8)."""
    name = args.paper
    try:
        paper = Paper(name, REPO / PAPERS / name, load_paper(REPO, name))
        record = built_exhibits(paper)
        if record is None:
            problems = ["it has no built exhibits"]
        else:
            studies = [
                current_study(study, record.environment)
                for study in paper.config.studies
            ]
            problems = check_exhibits(paper, record, studies, REPO)
    except CHECK_ERRORS as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    if problems:
        problems.append(f"forge paper build {name} rebuilds its exhibits")
    typed = check_manuscript(paper)
    for problem in (*problems, *typed):
        print(f"forge: {name}: {problem}", file=sys.stderr)
    if problems or typed:
        return 1
    print(f"forge: {name}: exhibits current, and no number with a unit typed")
    return 0


def current_study(name: str, environment: str, package: Path = PACKAGE) -> CurrentStudy:
    """Return a study's runs as its configs and the code define them now."""
    study = load_study(REPO, name)
    _, runs = defined_runs(study, environment, package)
    planned = _grouped(study, runs)
    variations = tuple((v.name, v.runs) for v in planned.variations)
    return CurrentStudy(planned.name, planned.kind, variations)


def _unready(plan: Plan) -> list[str]:
    """Return why a study can't feed exhibits: its runs that aren't done (EXP-7).

    A plan's runs are those of the current environment and code, so once all
    are done, they share one environment and none is stale.
    """
    hows = {
        "stale": "--rerun-stale",
        "failed": "--retry-failed",
        "new": "",
    }
    problems = []
    for state, option in hows.items():
        count = sum(1 for run in plan.runs if run.state == state)
        if count:
            command = " ".join(filter(None, ("forge run", plan.study, option)))
            found = "not run yet in this environment" if state == "new" else state
            total = _count(len(plan.runs), "run")
            problems.append(
                f"{plan.study}: {count} of {total} {found}: {command} comes first"
            )
    return problems


def _report(plan: Plan, launched: Launched) -> None:
    """Print how one packing or run ended, as soon as it did."""
    print(f"forge: {_named(plan, launched)}: {_ended(launched)}", flush=True)


def planned_event(plan: Plan, options: Options) -> Planned:
    """Return the event that says what will be launched."""
    packings, runs = chosen(plan, options)
    return Planned(
        format=FORMAT,
        event="planned",
        study=plan.study,
        packings=tuple(packing.inputs.packing_id for packing in packings),
        runs=tuple(
            ChosenRun(
                run_id=run.inputs.run_id,
                packing_id=run.inputs.identity.packing_id,
                variation=run.variation,
                replicate=run.replicate,
            )
            for run in runs
        ),
    )


def _tell_start(kind: Kind, launched: str) -> None:
    """Print that a packing or run starts, given its ID."""
    _tell(Started(format=FORMAT, event="started", kind=kind, id=launched))


def _tell_end(launched: Launched) -> None:
    """Print how a packing or run ended, as soon as it did."""
    _tell(
        Ended(
            format=FORMAT,
            event="ended",
            kind=launched.kind,
            id=launched.id,
            state=launched.state,
            failure=launched.failure,
        )
    )


def _tell(event: Event) -> None:
    """Print an event on a line of its own, whichever thread it comes from.

    If whoever read them is gone, the simulations go on all the same.
    """
    with _TELLING:
        try:
            print(event.model_dump_json(exclude_none=True), flush=True)
        except BrokenPipeError:
            # What's left to print goes nowhere, or Python fails on it at its end.
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())


def _named(plan: Plan, launched: Launched) -> str:
    """Name a packing or run: its short ID, and a run's variation and replicate."""
    short = launched.id[:SHORT_ID]
    if launched.kind == "packing":
        return f"packing {short}"
    found = next(r for r in plan.runs if r.inputs.run_id == launched.id)
    return f"run {short} ({found.variation}, replicate {found.replicate})"


def _ended(launched: Launched) -> str:
    """Say how a launch ended, with why it failed if it did."""
    failure = launched.failure
    if failure is None:
        return launched.state
    at = "" if failure.step is None else f" at step {failure.step}"
    return f"failed ({failure.reason}{at}): {failure.message}"


def run_summary(plan: Plan, launched: Sequence[Launched], options: Options) -> str:
    """Count how the packings and runs ended, then the runs left alone."""
    lines = [f"{plan.study}: nothing to launch"] if not launched else []
    for kind in ("packing", "run"):
        ended = [found.state for found in launched if found.kind == kind]
        if ended:
            counts = ", ".join(
                f"{ended.count(state)} {state}"
                for state in launch.STATES
                if state in ended
            )
            lines.append(f"{kind}s: {counts}")
    left = {
        "failed": "forge run --retry-failed retries them",
        "stale": "forge run --rerun-stale runs them anew",
    }
    asked = {"failed": options.retry_failed, "stale": options.rerun_stale}
    for state, how in left.items():
        count = sum(1 for r in plan.runs if r.state == state)
        if count and not asked[state]:
            lines.append(f"{_count(count, 'run')} {state}, left alone: {how}")
    return "\n".join(lines)


def plan_table(plan: Plan) -> str:
    """Return a plan as people read it: a row per run, then the counts."""
    header = ("variation", "replicate", "packing", "run", "state")
    rows = [
        (
            run.variation,
            str(run.replicate),
            run.inputs.identity.packing_id[:SHORT_ID],
            run.inputs.run_id[:SHORT_ID],
            run.state,
        )
        for run in plan.runs
    ]
    widths = [max(len(row[i]) for row in [header, *rows]) for i in range(len(header))]
    lines = [_row(row, widths) for row in [header, *rows]]
    variations = len(dict.fromkeys(run.variation for run in plan.runs))
    replicates = max(run.replicate for run in plan.runs)
    lines += [
        "",
        (
            f"{plan.study}: {_count(variations, 'variation')}"
            f" of {_count(replicates, 'replicate')}:"
            f" {_count(len(plan.runs), 'run')}"
            f" from {_count(len(plan.packings), 'packing')}"
        ),
        f"packings: {_states(p.state for p in plan.packings)}",
        f"runs: {_states(r.state for r in plan.runs)}",
    ]
    return "\n".join(lines)


def _row(cells: Sequence[str], widths: Sequence[int]) -> str:
    """Return a table's row, each cell padded to its column's width."""
    padded = (cell.ljust(width) for cell, width in zip(cells, widths, strict=True))
    return "  ".join(padded).rstrip()


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}{'' if number == 1 else 's'}"


def _states(states: Iterable[str]) -> str:
    """Count states, such as `12 done, 30 new`, in the order of STATES."""
    found = list(states)
    return ", ".join(f"{found.count(s)} {s}" for s in STATES if s in found)


def plan_answer(study: Study, plan: Plan) -> PlanAnswer:
    """Return a plan as `forge plan --json` answers, every input in full (EXP-5)."""
    label = labels(study.variations)
    return PlanAnswer(
        format=PLAN_FORMAT,
        study=plan.study,
        core_time=study.config.study.computing.core_time,
        packings=tuple(
            PackingAnswer(
                packing_id=packing.inputs.packing_id,
                state=packing.state,
                expected_time=packing.expected_time,
                inputs=packing.inputs,
            )
            for packing in plan.packings
        ),
        runs=tuple(
            RunAnswer(
                variation=run.variation,
                variation_label=label[run.variation],
                replicate=run.replicate,
                run_id=run.inputs.run_id,
                packing_id=run.inputs.identity.packing_id,
                state=run.state,
                expected_time=run.expected_time,
                inputs=run.inputs,
            )
            for run in plan.runs
        ),
    )


def results_answer(
    study: PlannedStudy,
    plan: Plan,
    label: Mapping[str, str],
    store: Path | None = None,
    results_id: str | None = None,
) -> ResultsAnswer:
    """Return a study's results as `forge results --json` answers.

    They're read from the results folder in the store, so they're what a paper
    would cite. Without one, no run is done. `label` has each variation's label, by
    its name.
    """
    values: Mapping[str, Values] = {}
    statistics: dict[str, dict[str, str]] = {}
    if store is not None and results_id is not None:
        reader = ResultsReader(store)
        folder = f"{RESULTS}/{study.name}/{results_id}"
        _, values = results_metrics(store / folder, folder)
        table = reader.output(study.name, results_id, STATISTICS_FILE).decode("utf-8")
        statistics = {row["variation"]: row for row in csv.DictReader(StringIO(table))}

    def of_run(variation: str, replicate: int) -> dict[str, float] | None:
        return {
            name: found[variation][replicate]
            for name, found in values.items()
            if replicate in found[variation]
        } or None

    def of_all(variation: str, statistic: str) -> dict[str, float] | None:
        row = statistics.get(variation, {})
        return {
            name: float(row[f"{name}_{statistic}"])
            for name in values
            if row[f"{name}_{statistic}"]
        } or None

    states = {run.inputs.run_id: run.state for run in plan.runs}
    return ResultsAnswer(
        format=RESULTS_FORMAT,
        study=study.name,
        test=study.kind.name,
        results_id=results_id,
        variations=tuple(
            VariationResults(
                name=variation.name,
                label=label[variation.name],
                runs=tuple(
                    RunResults(
                        replicate=replicate,
                        run_id=run_id,
                        # One can have ended since the plan was made.
                        state="done" if found else states[run_id],
                        values=found,
                    )
                    for replicate, run_id in variation.runs
                    for found in (of_run(variation.name, replicate),)
                ),
                mean=of_all(variation.name, "mean"),
                std=of_all(variation.name, "std"),
            )
            for variation in study.variations
        ),
    )


def as_json(answer: Model) -> str:
    """Return a command's answer as `--json` prints it: what's absent is left out."""
    return answer.model_dump_json(indent=2, exclude_none=True)


def run_store_init(_: argparse.Namespace) -> int:
    """Make the data store, or say it's one already (DATA-15)."""
    try:
        made = init_store(data_store(), STORE_SHOWN)
    except StoreError as error:
        print(f"forge: {error}", file=sys.stderr)
        return 1
    if made:
        print(f"forge: made a data store in {STORE_SHOWN}")
    else:
        print(f"forge: {STORE_SHOWN} is a data store already; nothing changed")
    return 0


def run_tests(args: argparse.Namespace) -> int:
    """Run every check of a tier, then name those that failed (QUAL-5)."""
    if not (MARKERS / "dev").is_file():
        message = (
            "forge test runs in the dev image, which holds the test tools (QUAL-4)"
        )
        raise RefusedError(message)
    tier: Tier = "quick" if args.quick else "full"
    failed = []
    for name, check in checks(REPO, tier):
        print(f"== {name}", flush=True)
        if not check():
            failed.append(name)
    if failed:
        print(f"forge: the {tier} tier failed: {', '.join(failed)}", file=sys.stderr)
        return 1
    print(f"forge: the {tier} tier passed")
    return 0


def checks(repo: Path, tier: Tier) -> list[tuple[str, Callable[[], bool]]]:
    """Return a tier's code checks and tests, in the order they run, with names.

    The quick tier leaves out the tests that run YADE; the full tier runs them
    after the others' tests (§10.1).
    """
    shell_tests = sorted(
        path.relative_to(repo).as_posix()
        for path in (repo / "tests" / "script").glob("*.sh")
    )
    hooks = sorted(
        path.relative_to(repo).as_posix()
        for path in (repo / "tools" / "hooks").iterdir()
    )
    # The workflows run some of the checks, so they cite requirements too.
    cited = ("tests", "app/tests", ".github/workflows")
    specs = ("docs/spec/project.md", "docs/spec/graphical-interface.md")
    spec = ("tools/check_spec.py", *specs, "--tests", *cited)
    yade_tests = [("simulation tests", partial(simulation_tests, repo))]
    # The caches would outlive the container in the mounted repo, and a new
    # container never finds them, so the tools keep none.
    return [
        ("spec", partial(run, repo, "python3", "-I", *spec)),
        ("Ruff lint", partial(run, repo, "ruff", "check", "--no-cache", ".")),
        (
            "Ruff format",
            partial(run, repo, "ruff", "format", "--check", "--no-cache", "."),
        ),
        ("mypy", partial(run, repo, "mypy", "--cache-dir=/dev/null")),
        ("pytest", partial(plain_tests, repo)),
        *(yade_tests if tier == "full" else []),
        (
            "ShellCheck",
            partial(
                run,
                repo,
                "shellcheck",
                "forge",
                *hooks,
                "tests/integration/run.sh",
                "tools/app-tests.sh",
                *shell_tests,
            ),
        ),
        *(
            (f"shell test {test}", partial(run, repo, "sh", test))
            for test in shell_tests
        ),
        ("secrets", partial(no_secrets, repo)),
        ("file sizes", partial(no_large_files, repo)),
    ]


def run(
    repo: Path, tool: str, *args: str, env: Mapping[str, str] | None = None
) -> bool:
    """Run a tool in the repo, its output going to ours; return whether it passed.

    `env` replaces the tool's environment variables; by default it gets ours.
    """
    executable = shutil.which(tool)
    if executable is None:
        print(f"forge: {tool} isn't installed", file=sys.stderr)
        return False
    done = subprocess.run(  # noqa: S603 - fixed commands, built by forge
        [executable, *args], cwd=repo, check=False, env=env
    )
    return done.returncode == 0


def plain_tests(repo: Path, parts: int | None = None) -> bool:
    """Run the tests that don't use YADE, in parts that run at once (QUAL-5).

    One process per CPU, up to `MAX_PARTS`, each takes its share of the tests
    (tests/conftest.py).
    """
    tool = shutil.which("pytest")
    if tool is None:
        print("forge: pytest isn't installed", file=sys.stderr)
        return False
    parts = parts or _processes()
    with tempfile.TemporaryDirectory() as folder:
        commands = {
            f"part {index + 1} of {parts}": (
                [tool, "-q", f"--part={index}/{parts}", f"--basetemp={folder}/{index}"],
                None,
            )
            for index in range(parts)
        }
        return _at_once(repo, commands, parts)


def simulation_tests(repo: Path) -> bool:
    """Run the tests that use YADE, inside YADE, on one thread (§10.1, REPRO-5).

    The simulation tests' files run at once, each in a YADE of its own with its
    own temporary and home folders, as the launcher starts YADE (decision 0012).
    By file, since a file's tests share their packings and runs: split test by
    test, they took 71 s instead of 38, on four of the Mac's CPUs.
    The regression tests follow alone, since each uses every CPU itself.

    YADE starts the system Python, which sees neither the repo's package nor
    the test tools, so both go on its path: the tools last, since they must
    replace none of the image's packages (QUAL-4, env/README.md).
    """
    tool = shutil.which("yade")
    if tool is None:
        print("forge: yade isn't installed", file=sys.stderr)
        return False
    paths = [os.environ.get("PYTHONPATH", ""), sysconfig.get_path("purelib")]
    env = {**os.environ, "PYTHONPATH": ":".join(path for path in paths if path)}
    yade = ["-j1", "-n", "-x", "tests/simulation/run.py"]
    with tempfile.TemporaryDirectory() as folder:
        commands = {}
        for path in sorted((repo / "tests" / "simulation").glob("test_*.py")):
            file = path.relative_to(repo).as_posix()
            own = Path(folder, path.stem)
            own.mkdir()
            commands[file] = (
                [tool, *yade, file],
                {**env, "HOME": str(own), "TMPDIR": str(own)},
            )
        passed = _at_once(repo, commands, _processes())
    return run(repo, "yade", *yade, "tests/regression", env=env) and passed


def _processes() -> int:
    """Return how many processes share the tests: one per CPU, up to `MAX_PARTS`."""
    return min(os.process_cpu_count() or 1, MAX_PARTS)


def _at_once(
    repo: Path,
    commands: Mapping[str, tuple[list[str], Mapping[str, str] | None]],
    processes: int,
) -> bool:
    """Run commands, each with its environment, at once; return whether all passed.

    Each goes by its name. Once all have ended, prints the last line of those
    that passed, and all the output of those that failed.
    """

    def start(
        command: tuple[list[str], Mapping[str, str] | None],
    ) -> subprocess.CompletedProcess[str]:
        argv, env = command
        return subprocess.run(  # noqa: S603 - fixed commands, built by forge
            argv,
            cwd=repo,
            env=env,
            check=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )

    with ThreadPoolExecutor(processes) as pool:
        done = list(pool.map(start, commands.values()))
    for name, ended in zip(commands, done, strict=True):
        shown = ended.stdout.strip()
        if ended.returncode == 0:
            shown = shown.rpartition("\n")[2]
        print(f"{name}: {shown}", flush=True)
    return all(ended.returncode == 0 for ended in done)


def no_secrets(repo: Path) -> bool:
    """Check that no commit holds a secret, nor what's staged for one (QUAL-7)."""
    scan = ("gitleaks", "git", "--no-banner", "--log-level", "warn")
    history = run(repo, *scan, ".")
    return run(repo, *scan, "--staged", ".") and history


def no_large_files(repo: Path) -> bool:
    """Check that no file in git is MAX_FILE_BYTES or larger (QUAL-7)."""
    found = large_files(repo)
    if found:
        print(f"files of {MAX_FILE_BYTES:,} bytes or more (DATA-1):", file=sys.stderr)
        for name in found:
            print(f"  {name}", file=sys.stderr)
    return not found


def large_files(repo: Path) -> list[str]:
    """Return the files in git, as named there, of MAX_FILE_BYTES or more."""
    git = shutil.which("git")
    if git is None:
        message = "git isn't installed"
        raise RefusedError(message)
    listed = subprocess.run(  # noqa: S603 - fixed command, built by forge
        [git, "ls-files", "-z"], cwd=repo, capture_output=True, check=True
    ).stdout
    return [
        name
        for name in map(os.fsdecode, listed.split(b"\0"))
        if name
        and (path := repo / name).is_file()
        and not path.is_symlink()
        and path.stat().st_size >= MAX_FILE_BYTES
    ]
