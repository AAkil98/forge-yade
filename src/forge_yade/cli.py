# SPDX-License-Identifier: MIT
"""The forge commands: parsing them, and running them (§5.2).

The forge entry script starts a container and runs this module in it, with
the script's arguments unchanged (docs/interfaces/host.md §4). Exit codes are
the Commands interface's (§5.5): 0 success, 1 failure, 2 usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import sysconfig
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from forge_yade.config.files import ConfigError
from forge_yade.config.study import check_name, load_study
from forge_yade.orchestration.plan import STATES, PlanError, make_plan
from forge_yade.store.directories import DirectoryError
from forge_yade.store.layout import StoreError, init_store, open_store

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence

    from pydantic import JsonValue

    from forge_yade.orchestration.plan import Plan

Tier = Literal["quick", "full"]
"""A test tier that `forge test` runs (QUAL-5)."""

# The package lives in the repo's src/ folder, never in the image (ENV-2).
REPO = Path(__file__).resolve().parents[2]

# The images' marker files (REPRO-1, host.md §2).
MARKERS = Path("/etc/forge-yade")

# No file in git may be this large or larger (QUAL-7, DATA-1).
MAX_FILE_BYTES = 1_000_000

# The data store, as messages name it: the container sees it only at its
# mount point, not at its path on the host (data-store.md §4).
STORE_SHOWN = "FORGE_DATA_STORE's folder"

# How many hex digits of an ID `forge plan` shows; --json shows them whole.
SHORT_ID = 12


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
            " run's state, and its inputs as the launcher will write them"
        ),
    )
    plan.set_defaults(command=run_plan)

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
    except (StoreError, ConfigError, DirectoryError, PlanError) as error:
        for problem in str(error).splitlines():
            print(f"forge: {problem}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(plan_document(plan), indent=2, ensure_ascii=False))
    else:
        print(plan_table(plan))
    return 0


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


def plan_document(plan: Plan) -> dict[str, JsonValue]:
    """Return a plan as one JSON document, with every input in full (EXP-5)."""
    return {
        "study": plan.study,
        "packings": [
            {
                "packing_id": packing.inputs.packing_id,
                "state": packing.state,
                "inputs": packing.inputs.model_dump(mode="json", exclude_none=True),
            }
            for packing in plan.packings
        ],
        "runs": [
            {
                "variation": run.variation,
                "replicate": run.replicate,
                "run_id": run.inputs.run_id,
                "packing_id": run.inputs.identity.packing_id,
                "state": run.state,
                "inputs": run.inputs.model_dump(mode="json", exclude_none=True),
            }
            for run in plan.runs
        ],
    }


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
    spec = ("tools/check_spec.py", "docs/spec/project.md", "--tests", "tests")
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
        ("pytest", partial(run, repo, "pytest")),
        *(yade_tests if tier == "full" else []),
        (
            "ShellCheck",
            partial(
                run, repo, "shellcheck", "forge", "tools/hooks/pre-push", *shell_tests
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


def simulation_tests(repo: Path) -> bool:
    """Run the tests that use YADE, inside YADE, on one thread (§10.1, REPRO-5).

    YADE starts the system Python, which sees neither the repo's package nor
    the test tools, so both go on its path: the tools last, since they must
    replace none of the image's packages (QUAL-4, env/README.md).
    """
    paths = [os.environ.get("PYTHONPATH", ""), sysconfig.get_path("purelib")]
    env = {**os.environ, "PYTHONPATH": ":".join(path for path in paths if path)}
    script = "tests/simulation/run.py"
    return run(repo, "yade", "-j1", "-n", "-x", script, env=env)


def no_secrets(repo: Path) -> bool:
    """Check that no commit in the repo's history holds a secret (QUAL-7)."""
    return run(repo, "gitleaks", "git", "--no-banner", "--log-level", "warn", ".")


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
