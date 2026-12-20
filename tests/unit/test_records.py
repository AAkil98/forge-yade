# SPDX-License-Identifier: MIT
"""Unit tests of what provenance records hold (src/forge_yade/provenance/records.py).

The code fields are read from test repos made for each test; the machine
fields, from /proc files made up for the tests.
"""

from __future__ import annotations

import platform
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade.provenance.records import (
    ProvenanceError,
    code,
    machine,
    memory,
    write_record,
)
from forge_yade.schemas.run_directory import OUTCOME_FILE, Outcome, read
from tests.unit.repos import commit, git, make_repo

if TYPE_CHECKING:
    from collections.abc import Callable

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"

X86 = """processor\t: 0
vendor_id\t: GenuineIntel
model name\t: Intel(R) Xeon(R) Gold 6338 CPU @ 2.00GHz

processor\t: 1
model name\t: another CPU
"""
"""A made-up /proc/cpuinfo of amd64, with two processors."""

ARM = """processor\t: 0
BogoMIPS\t: 48.00
CPU implementer\t: 0x61
CPU architecture: 8
CPU part\t: 0x000
"""
"""/proc/cpuinfo's first processor, as the arm64 image sees it (decision 0012)."""

MEMINFO = "MemTotal:        8124192 kB\nMemFree:         1000 kB\n"
"""A made-up /proc/meminfo."""

MEMORY = 8124192 * 1024
"""MEMINFO's total, in bytes."""


EXHIBIT = "papers/p/exhibits/fig.pdf"
"""A built exhibit, committed with its paper."""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a test repo with a file committed in each folder that matters."""
    made = make_repo(tmp_path / "repo")
    for name in ("src/a.py", "docs/a.md", "papers/p/main.tex", EXHIBIT):
        commit(made, name, "committed\n")
    return made


def write(repo: Path, name: str) -> None:
    """Write a file into the repo, without adding it."""
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("changed\n")


# Tests of the code fields, for REPRO-7 and REPRO-9.


@pytest.mark.req("REPRO-7")
def test_the_commit_is_the_checkouts(repo: Path) -> None:
    """The full hash of HEAD, in a clean checkout."""
    found = code(repo)
    assert found.commit == git(repo, "rev-parse", "HEAD").strip()
    assert not found.uncommitted


def changed(name: str) -> Callable[[Path], None]:
    """Return a change that writes `name`, tracked or not, without adding it."""
    return lambda repo: write(repo, name)


def deleted(repo: Path) -> None:
    """Delete a tracked file."""
    (repo / "src/a.py").unlink()


def staged(repo: Path) -> None:
    """Add a new file at the top, so git tracks it."""
    write(repo, "notes.txt")
    git(repo, "add", "notes.txt")


def renamed(repo: Path) -> None:
    """Rename a tracked file."""
    git(repo, "mv", "docs/a.md", "docs/b.md")


@pytest.mark.req("REPRO-9")
@pytest.mark.parametrize(
    ("change", "counts"),
    [
        pytest.param(changed("README.md"), True, id="tracked file changed"),
        pytest.param(changed("docs/a.md"), True, id="tracked file in docs"),
        pytest.param(deleted, True, id="tracked file deleted"),
        pytest.param(staged, True, id="new file staged"),
        pytest.param(renamed, True, id="file renamed"),
        pytest.param(changed("src/new.py"), True, id="untracked in src"),
        pytest.param(changed("env/x/y.txt"), True, id="untracked in env"),
        pytest.param(changed("catalog/m.toml"), True, id="untracked in catalog"),
        pytest.param(changed("studies/s/a.toml"), True, id="untracked in studies"),
        pytest.param(changed("papers/p/b.tex"), True, id="untracked in papers"),
        pytest.param(changed("scratch.txt"), False, id="untracked at the top"),
        pytest.param(changed("docs/notes.md"), False, id="untracked in docs"),
        pytest.param(changed(EXHIBIT), False, id="exhibit rebuilt"),
        pytest.param(changed("papers/p/exhibits/new.pdf"), False, id="exhibit built"),
    ],
)
def test_what_counts_as_uncommitted(
    repo: Path, change: Callable[[Path], None], *, counts: bool
) -> None:
    """Changes to tracked files and untracked code count; built exhibits don't."""
    change(repo)
    assert code(repo).uncommitted is counts


@pytest.mark.req("REPRO-9")
def test_a_folder_that_isnt_a_repo_has_no_code_fields(tmp_path: Path) -> None:
    """A record can't say what code ran, so it isn't written."""
    with pytest.raises(ProvenanceError, match="git rev-parse failed"):
        code(tmp_path)


# Tests of the machine fields, for REPRO-7 and decision 0012.


def proc(tmp_path: Path, cpuinfo: str) -> tuple[Path, Path]:
    """Write made-up /proc/cpuinfo and /proc/meminfo files, and return them."""
    paths = tmp_path / "cpuinfo", tmp_path / "meminfo"
    paths[0].write_text(cpuinfo, encoding="utf-8")
    paths[1].write_text(MEMINFO, encoding="utf-8")
    return paths


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize(
    ("kernel", "cpuinfo", "expected"),
    [
        ("x86_64", X86, ("amd64", "Intel(R) Xeon(R) Gold 6338 CPU @ 2.00GHz")),
        ("aarch64", ARM, ("arm64", "implementer 0x61, part 0x000")),
    ],
)
def test_the_machine_is_as_the_container_sees_it(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    kernel: str,
    cpuinfo: str,
    expected: tuple[str, str],
) -> None:
    """The first CPU's model name or, without one, its codes; MemTotal in bytes."""
    monkeypatch.setattr(platform, "machine", lambda: kernel)
    found = machine(*proc(tmp_path, cpuinfo))
    assert (found.architecture, found.cpu) == expected
    assert found.memory == MEMORY
    assert found.cpus >= 1
    assert found.os == f"{platform.uname().system} {platform.uname().release}"


@pytest.mark.req("REPRO-7", "ENV-3")
def test_another_architecture_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Only amd64 and arm64 are supported (ENV-3)."""
    monkeypatch.setattr(platform, "machine", lambda: "riscv64")
    with pytest.raises(ProvenanceError, match="not 'riscv64'"):
        machine(*proc(tmp_path, X86))


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("processor\t: 0\n", "names no CPU model"),
        ("processor\t: 0\nCPU implementer\t: 0x61\n", "names no CPU model"),
    ],
)
def test_a_cpu_without_a_model_or_codes_is_refused(
    tmp_path: Path, text: str, problem: str
) -> None:
    """A record must say what the machine was."""
    with pytest.raises(ProvenanceError, match=problem):
        machine(*proc(tmp_path, text))


@pytest.mark.req("REPRO-7")
@pytest.mark.parametrize("total", ["8124192", "8 GB", "lots kB", ""])
def test_memory_must_be_a_number_of_kilobytes(total: str) -> None:
    """MemTotal is in kB in every kernel forge runs on."""
    with pytest.raises(ProvenanceError, match="isn't a number of kB"):
        memory({"MemTotal": total})


@pytest.mark.req("REPRO-7")
def test_a_missing_proc_file_is_named(tmp_path: Path) -> None:
    """Outside Linux, there's no /proc to read."""
    with pytest.raises(ProvenanceError, match="can't be read"):
        machine(tmp_path / "cpuinfo", tmp_path / "meminfo")


# Tests of writing records, for run-directory.md §4 and DATA-3.


@pytest.mark.req("REPRO-7", "DATA-3")
def test_a_record_is_written_whole_and_never_replaced(tmp_path: Path) -> None:
    """It reads back as written, no temporary file stays, and a second is refused."""
    record = read(EXAMPLES / "failed-run" / OUTCOME_FILE, Outcome)
    path = tmp_path / OUTCOME_FILE
    write_record(path, record)
    assert read(path, Outcome) == record
    assert [found.name for found in tmp_path.iterdir()] == [OUTCOME_FILE]
    with pytest.raises(FileExistsError, match="never replaced"):
        write_record(path, record)
