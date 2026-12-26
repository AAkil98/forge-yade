# SPDX-License-Identifier: MIT
"""Checks of the repo itself: its pins, its records and what git holds.

Each rule is a function that returns what breaks it. It must find nothing in
the repo, and it must find the fault in a made-up case.
"""

from __future__ import annotations

import importlib.util
import io
import re
import shutil
import subprocess
import tokenize
from pathlib import Path, PurePosixPath

import pytest

from forge_yade.schemas import data_store, results, run_directory

REPO = Path(__file__).resolve().parents[2]
SPEC = "docs/spec/project.md"
HANDOFF = "docs/handoff.md"


def git(*args: str) -> str:
    """Run git in the repo; return its output."""
    tool = shutil.which("git")
    assert tool is not None, "git isn't installed"
    done = subprocess.run(  # noqa: S603 - fixed commands, built by these tests
        [tool, *args], cwd=REPO, check=True, capture_output=True, text=True
    )
    return done.stdout


def tracked() -> list[str]:
    """Return every file in git, as named there."""
    return git("ls-files", "-z").split("\0")[:-1]


def text_of(name: str) -> str:
    """Return a file's text."""
    return (REPO / name).read_text(encoding="utf-8")


# The environment's definition is pinned, for REPRO-2.

DIGEST = r"@sha256:[0-9a-f]{64}"
SNAPSHOT = re.compile(r"^ARG SNAPSHOT=\d{8}T\d{6}Z$", re.MULTILINE)
PIP = re.compile(r"-m pip\b[^&]*\binstall\b[^&]*")
LOCKED = re.compile(
    r"[A-Za-z0-9._-]+==\S+(?: ; [^#]+?)?(?: --hash=sha256:[0-9a-f]{64})+"
)
"""A package at one version, where it's needed if not everywhere, and its hashes."""

FROM_OURS = "FROM ${ENVIRONMENT}"
"""What the dev image starts from: the environment image, whose digest the
images workflow gives."""


def instructions(dockerfile: str) -> list[str]:
    """Return a Dockerfile's instructions, one line each, without comments."""
    lines = [line for line in dockerfile.splitlines() if not line.startswith("#")]
    return [
        found
        for line in "\n".join(lines).replace("\\\n", " ").splitlines()
        if (found := " ".join(line.split()))
    ]


def unpinned(dockerfile: str) -> list[str]:
    """Return a Dockerfile's instructions that could give another image later."""
    found = instructions(dockerfile)
    bases = [line for line in found if line.startswith("FROM ")]
    snapshot = SNAPSHOT.search(dockerfile) and "APT::Snapshot" in dockerfile
    return [
        line
        for line in found
        if (line in bases and line != FROM_OURS and not re.search(f"{DIGEST}$", line))
        or ("apt-get install" in line and not snapshot and bases != [FROM_OURS])
        or any("--require-hashes" not in pip for pip in PIP.findall(line))
        or ("https://" in line and "sha256sum -c" not in line)
    ]


def unlocked(lock: str) -> list[str]:
    """Return a requirements lock's lines without a version and its hashes."""
    kept = [line for line in lock.splitlines() if not line.lstrip().startswith("#")]
    joined = "\n".join(kept).replace("\\\n", " ").splitlines()
    lines = [" ".join(line.split()) for line in joined]
    return [line for line in lines if line and not LOCKED.fullmatch(line)]


@pytest.mark.req("REPRO-2")
@pytest.mark.parametrize("image", ["environment", "dev"])
def test_every_version_in_an_image_is_pinned(image: str) -> None:
    """The base by digest, Ubuntu's packages by snapshot, the others by hash."""
    assert unpinned(text_of(f"env/{image}/Dockerfile")) == []
    assert unlocked(text_of(f"env/{image}/requirements.lock")) == []


@pytest.mark.req("REPRO-2", "ENV-5")
def test_the_dev_image_starts_from_the_environments_digest() -> None:
    """Not from the tag its Dockerfile names for builds by hand."""
    workflow = text_of(".github/workflows/images.yml")
    given = re.findall(r"\bENVIRONMENT=(.*)", workflow)
    assert given
    assert all(
        value.endswith("@${{ steps.environment.outputs.digest }}") for value in given
    )


@pytest.mark.req("QUAL-4", "ENV-5")
def test_an_unchanged_environment_is_the_pinned_one() -> None:
    """A rebuild would get another digest than the one studies run on (0033)."""
    workflow = text_of(".github/workflows/images.yml")
    pinned = workflow.index("- id: pinned")
    rebuilt = workflow.index("- id: rebuilt")
    assert "-- env/environment; then" in workflow[pinned:rebuilt]
    assert "env/images.lock" in workflow[pinned:rebuilt]
    build = workflow[rebuilt : workflow.index("- id: environment")]
    assert "if: steps.pinned.outputs.digest == ''" in build


@pytest.mark.req("REPRO-2")
@pytest.mark.parametrize(
    "line",
    [
        "FROM ubuntu:26.04",
        "FROM ${BASE}",
        "RUN apt-get update \\\n && apt-get install -y yade",
        "RUN python3 -m pip install --no-deps numpy==2.0.0",
        "RUN curl -O https://example.org/tool.tar.gz",
    ],
)
def test_an_unpinned_version_is_found(line: str) -> None:
    """Whatever installs it."""
    assert unpinned(f"# A comment\n{line}\n") == instructions(line)


@pytest.mark.req("REPRO-2")
def test_an_unlocked_package_is_found() -> None:
    """Without its version, or without a hash."""
    lock = f"a==1.0 \\\n    --hash=sha256:{'0' * 64}\n    # via b\nb==2.0\nc>=3\n"
    unhashed = "d==4 ; sys_platform == 'win32'"
    assert unlocked(lock + unhashed) == ["b==2.0", "c>=3", unhashed]


# What git holds, for DATA-1, SCOPE-1 and ARCH-6.

STORED = {
    data_store.STORE_FILE,
    run_directory.INPUTS_FILE,
    run_directory.PACKING_FILE,
    run_directory.SERIES_FILE,
    run_directory.OUTCOME_FILE,
    run_directory.FAILURE_FILE,
    run_directory.PROVENANCE_FILE,
    results.METRICS_FILE,
    results.STATISTICS_FILE,
}
"""The files that make up a data store's packings, runs and results."""

MAY_HOLD = {
    "tests/examples/**": STORED,  # made up for the tests (QUAL-1)
    "tests/regression/*/*": {*results.OUTPUTS, results.PROVENANCE_FILE},  # QUAL-3
    "papers/*/exhibits/*": {results.PROVENANCE_FILE},  # the exhibits' own (PAPER-6)
}
"""Where git may hold files of those names, and which."""

USES_NO_NOTEBOOK = ("src/", "papers/", "studies/", "catalog/", "tools/", "forge")
"""Where results and exhibits come from."""


def stored_in_git(names: list[str]) -> list[str]:
    """Return the packings', runs' and results' files that git may not hold."""
    return [
        name
        for name in names
        if (path := PurePosixPath(name)).name in STORED
        and not any(
            path.full_match(where) and path.name in which
            for where, which in MAY_HOLD.items()
        )
    ]


def reads_notebooks(files: dict[str, str]) -> list[str]:
    """Return the files, by name with their text, that mention a notebook."""
    return [
        name for name, text in files.items() if "notebooks" in text or ".ipynb" in text
    ]


@pytest.mark.req("DATA-1")
def test_git_holds_no_packing_run_or_result() -> None:
    """Except reference values and the tests' made-up examples."""
    assert stored_in_git(tracked()) == []


@pytest.mark.req("DATA-1")
def test_a_run_in_git_is_found() -> None:
    """Wherever it is, regression tests' folders included."""
    allowed = [
        "tests/examples/run-directory/1/complete-run/series.csv",
        "tests/regression/a-study/metrics.csv",
        "papers/demo/exhibits/provenance.json",
        "src/forge_yade/cli.py",
    ]
    found = [
        "runs/0123/series.csv",
        "tests/regression/a-study/series.csv",
        "papers/demo/packing.npz",
    ]
    assert stored_in_git([*allowed, *found]) == found


@pytest.mark.req("SCOPE-1")
def test_git_holds_no_lab_data_yet() -> None:
    """Until forge reads the mark that says a dataset may be published (DATA-12).

    The code that reads it replaces this test with a check of each dataset.
    """
    assert [name for name in tracked() if name.startswith("data/")] == []


@pytest.mark.req("ARCH-6")
def test_nothing_that_makes_results_uses_a_notebook() -> None:
    """Notebooks are for exploration only."""
    names = [name for name in tracked() if name.startswith(USES_NO_NOTEBOOK)]
    texts = {}
    for name in names:
        try:
            texts[name] = text_of(name)
        except UnicodeDecodeError:  # a figure
            continue
    assert "forge" in texts
    assert reads_notebooks(texts) == []


@pytest.mark.req("ARCH-6")
def test_a_use_of_a_notebook_is_found() -> None:
    """By its folder or by its file."""
    files = {"a.py": 'open("notebooks/x.csv")', "b.py": 'run("x.ipynb")', "c.py": ""}
    assert reads_notebooks(files) == ["a.py", "b.py"]


# Each machine sets its own paths, for DATA-2.

ABSOLUTE = re.compile(
    r"""(?:^|[\s=(\[{,:`])(?:[bfr]{0,2}["'])?(~?/[A-Za-z][^\s"'`,)]*)"""
)
"""An absolute path, or one in the home folder, where a word or a string starts."""

FIXED = re.compile(r"/(?:forge/|etc/forge-yade|proc\b|dev/null|tmp\b|absolute/path$)")
"""The paths that depend on no machine: those inside the container, and the one
that `forge`'s message on its settings gives as an example."""

CODE_AND_CONFIGS = ("src/", "catalog/", "studies/", "papers/", "tools/hooks/", "forge")
"""What must hold no other. The other tools handle no data, and the paths in
`prune_images.py` are GitHub's."""


def absolute_paths(text: str) -> list[str]:
    """Return the absolute paths in a file that depend on the machine."""
    return [
        path
        for line in text.splitlines()
        for path in ABSOLUTE.findall(line)
        if not FIXED.match(path)
    ]


@pytest.mark.req("DATA-2")
def test_no_code_or_config_holds_a_machines_path() -> None:
    """Exhibits aside, which are built."""
    names = [
        name
        for name in tracked()
        if name.startswith(CODE_AND_CONFIGS) and "/exhibits/" not in name
    ]
    assert {"forge", "src/forge_yade/cli.py"} < set(names)
    found = {name: absolute_paths(text_of(name)) for name in names}
    assert {name: paths for name, paths in found.items() if paths} == {}


@pytest.mark.req("DATA-2")
@pytest.mark.parametrize(
    ("line", "found"),
    [
        ('STORE = Path("/Users/someone/data")', ["/Users/someone/data"]),
        ("store = '/scratch/forge'", ["/scratch/forge"]),
        ("FORGE_DATA_STORE=/home/someone/data", ["/home/someone/data"]),
        ('cd "~/data"', ["~/data"]),
        ('CPUINFO = Path("/proc/cpuinfo")', []),
        ('target=/forge/store "$repo"/papers https://example.org/a a/b', []),
    ],
)
def test_a_machines_path_is_found(line: str, found: list[str]) -> None:
    """In Python, in a config or in a shell script."""
    assert absolute_paths(line) == found


# Unit tests run without YADE, for QUAL-1.


@pytest.mark.req("QUAL-1")
def test_plain_tests_cant_import_yade() -> None:
    """Only the yade launcher puts its package on the path (env/README.md)."""
    assert importlib.util.find_spec("yade") is None


# Findings are fixed, not silenced, for QUAL-6.

SILENCES = {
    re.compile(r"#\s*noqa\b(.*)"): re.compile(r": [A-Z]+\d+(, ?[A-Z]+\d+)* - \S.*"),
    re.compile(r"#\s*type:\s*ignore(.*)"): re.compile(r"\[[a-z, -]+\]\s+# \S.*"),
    re.compile(r"#\s*shellcheck disable=(.*)"): re.compile(r"SC\d+(,SC\d+)* # \S.*"),
}
"""What silences a finding on one line, and how it must go on: which finding,
then why."""

WHOLE_FILES = re.compile(r"#\s*(?:(?:ruff|flake8):|mypy:|fmt:\s*(?:off|skip))")
"""What silences more than a line, which takes a decision record."""


def comments(name: str, text: str) -> list[tuple[int, str]]:
    """Return a file's comments and their lines; strings in Python aren't any."""
    if name.endswith(".py"):
        tokens = tokenize.generate_tokens(io.StringIO(text).readline)
        return [(t.start[0], t.string) for t in tokens if t.type == tokenize.COMMENT]
    return [(n, line) for n, line in enumerate(text.splitlines(), 1) if "#" in line]


def silenced_without_a_reason(name: str, text: str) -> list[str]:
    """Return where a file silences a finding without saying which, or why."""
    return [
        f"{name}:{line}"
        for line, comment in comments(name, text)
        if WHOLE_FILES.search(comment)
        or any(
            (found := silence.search(comment)) and not reason.fullmatch(found[1])
            for silence, reason in SILENCES.items()
        )
    ]


@pytest.mark.req("QUAL-6")
def test_every_silenced_finding_says_why() -> None:
    """In Python, shell scripts and workflows."""
    names = [
        name
        for name in tracked()
        if name == "forge"
        or name.startswith("tools/hooks/")
        or name.endswith((".py", ".sh", ".yml"))
    ]
    assert [
        where
        for name in names
        for where in silenced_without_a_reason(name, text_of(name))
    ] == []


@pytest.mark.req("QUAL-6")
@pytest.mark.parametrize(
    ("name", "line", "fine"),
    [
        ("a.py", "x = 1  # noqa: S101 - made up", True),
        ("a.py", "x = 1  # noqa: S101", False),
        ("a.py", "x = 1  # noqa", False),
        ("a.py", "x = 1  # type: ignore[misc]  # made up", True),
        ("a.py", "x = 1  # type: ignore[misc]", False),
        ("a.py", "# ruff: noqa: S101 - made up", False),
        ("a.py", 'x = "# noqa"', True),
        ("a.sh", "# shellcheck disable=SC2016 # made up", True),
        ("a.sh", "# shellcheck disable=SC2016", False),
    ],
)
def test_a_finding_silenced_without_a_reason_is_found(
    name: str, line: str, *, fine: bool
) -> None:
    """A whole file's needs a decision record, whatever it says."""
    assert silenced_without_a_reason(name, f"{line}\n") == (
        [] if fine else [f"{name}:1"]
    )


# Decision records, for QUAL-10.

PARTS = ("Context", "Decision", "Alternatives considered", "Consequences")


def missing_parts(record: str) -> list[str]:
    """Return the parts a decision record lacks or leaves empty."""
    # A record of several decisions numbers them: "Decision 1: ...".
    record = re.sub(r"(?m)^## Decision \d+: .+$", "## Decision", record)
    _, *sections = re.split(r"^## ", record, flags=re.MULTILINE)
    written = {
        title.strip()
        for title, _, body in (section.partition("\n") for section in sections)
        if body.strip()
    }
    return [part for part in PARTS if part not in written]


@pytest.mark.req("QUAL-10")
def test_every_decision_record_has_its_four_parts() -> None:
    """And a number of its own, the same in its name and its title."""
    records = sorted((REPO / "docs/decisions").glob("*.md"))
    numbers = [path.name[:4] for path in records]
    assert numbers == [f"{n:04}" for n in range(1, len(records) + 1)]
    for path, number in zip(records, numbers, strict=True):
        text = path.read_text(encoding="utf-8")
        assert text.startswith(f"# {number}. "), path.name
        assert missing_parts(text) == [], path.name


@pytest.mark.req("QUAL-10")
def test_a_missing_part_is_found() -> None:
    """An empty one too."""
    record = "# 0001. A\n\n## Context\n\nx\n\n## Decision\n\n## Consequences\n\nx\n"
    assert missing_parts(record) == ["Decision", "Alternatives considered"]
    several = "## Decision 1: one\n\nx\n\n## Decision 2: two\n\nx\n"
    assert missing_parts(record + several) == ["Alternatives considered"]


# The handoff names commits that every clone has, for AGENT-2.

HASH = re.compile(r"\b(?=[a-f]*\d)(?=\d*[a-f])[0-9a-f]{7,40}\b(?!…)")
"""A commit's hash: hexadecimal, with a digit and a letter, and not cut short
with an ellipsis, as an image's digest is."""


def exists(commit: str) -> bool:
    """Return whether the repo has a commit."""
    try:
        git("cat-file", "-e", f"{commit}^{{commit}}")
    except subprocess.CalledProcessError:
        return False
    return True


@pytest.mark.req("AGENT-2")
def test_the_commits_in_the_handoff_exist() -> None:
    """In CI, whose clone has only what was pushed and not since squashed away."""
    named = HASH.findall(text_of(HANDOFF))
    assert named
    assert [commit for commit in named if not exists(commit)] == []


@pytest.mark.req("AGENT-2")
def test_a_commit_that_doesnt_exist_is_found() -> None:
    """Words, run numbers and shortened digests aren't commits."""
    text = "at 0123abc, not `4817e449…`, defaced or 51342128431"
    assert HASH.findall(text) == ["0123abc"]
    assert not exists("0123abc" + "0" * 33)


# The agreed spec changes by decision record, for ROAD-3.

EXPLAINED = re.compile(r"\b0\d{3}\b|\beditorial\b", re.IGNORECASE)
"""What a commit that changes the spec says: a decision's number, or that the
change is editorial."""

EXCEPTIONS = {
    # The benchmark (#59): only measured figures changed, as its pull request
    # says, but not its commit. Written before this check.
    "c9ec295",
}


def unexplained(messages: dict[str, str]) -> list[str]:
    """Return the commits, by hash with their message, that don't explain it."""
    return [
        commit
        for commit, message in messages.items()
        if not EXPLAINED.search(message) and commit not in EXCEPTIONS
    ]


@pytest.mark.req("ROAD-3")
def test_every_change_to_the_agreed_spec_is_explained() -> None:
    """Since the last spec tag, commit by commit."""
    agreed = git("describe", "--tags", "--abbrev=0", "--match", "spec-v*").strip()
    log = git("log", "--format=%h", "--abbrev=7", f"{agreed}..HEAD", "--", SPEC)
    messages = {
        commit: git("show", "-s", "--format=%B", commit) for commit in log.split()
    }
    assert unexplained(messages) == []


@pytest.mark.req("ROAD-3")
def test_an_unexplained_change_is_found() -> None:
    """A commit that names no decision, nor says that it's editorial."""
    messages = {
        "1111111": "docs: change a margin",
        "2222222": "docs: change a margin (0021)",
        "3333333": "docs: fix a typo\n\nEditorial.",
    }
    assert unexplained(messages) == ["1111111"]
