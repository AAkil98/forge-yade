# SPDX-License-Identifier: MIT
"""What the launcher measures for provenance records, and how it writes them.

A packing's or run's `provenance.json` and `failure.json` hold, besides what
the simulation reports in `outcome.json`, what only the launcher sees
(REPRO-7, decision 0012). It measures them in the container:

- the code: the commit of the repo's checkout, and whether it had
  uncommitted changes, as REPRO-9 counts them;
- the machine: the architecture, the CPU's model, the logical CPUs the
  process may use, the memory and the kernel.

Records are written whole or not at all (run-directory.md §4).
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import tempfile
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Literal

from forge_yade.schemas.run_directory import Code, Machine

if TYPE_CHECKING:
    from forge_yade.schemas.base import Model

CPUINFO = Path("/proc/cpuinfo")
MEMINFO = Path("/proc/meminfo")

ARCHITECTURES: dict[str, Literal["amd64", "arm64"]] = {
    "x86_64": "amd64",
    "amd64": "amd64",
    "aarch64": "arm64",
    "arm64": "arm64",
}
"""The architectures forge runs on (ENV-3), by the names the kernel gives them."""

WATCHED = ("src", "env", "catalog", "studies", "papers")
"""The folders where an untracked file counts as an uncommitted change (REPRO-9)."""


class ProvenanceError(Exception):
    """Something a record needs that can't be measured; the message says what."""


def code(repo: Path) -> Code:
    """Return the commit of `repo`'s checkout, and whether it had uncommitted changes.

    Uncommitted changes are as REPRO-9 counts them: changes to tracked files,
    and untracked files under `src/`, `env/`, `catalog/`, `studies/` or
    `papers/`, but not in `papers/*/exhibits/`, which builds write.
    """
    commit = _git(repo, "rev-parse", "HEAD").strip()
    status = _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    return Code(commit=commit, uncommitted=uncommitted(status))


def changed_since(repo: Path, commit: str, paths: list[Path]) -> list[str]:
    """Return which of `paths` differ now from `commit`, as paths in `repo`."""
    names = [path.relative_to(repo).as_posix() for path in paths]
    return _git(repo, "diff", "--name-only", commit, "--", *names).splitlines()


def uncommitted(status: str) -> bool:
    """Return whether `git status --porcelain=v1 -z` shows a change REPRO-9 counts."""
    entries = iter(status.split("\0"))
    for entry in entries:
        if not entry:
            continue
        kind, path = entry[:2], entry[3:]
        paths = [path]
        if "R" in kind or "C" in kind:
            paths.append(next(entries, ""))
        untracked = kind == "??"
        if any(_counts(found, untracked=untracked) for found in paths if found):
            return True
    return False


def _counts(path: str, *, untracked: bool) -> bool:
    """Return whether a change to `path` counts as uncommitted (REPRO-9)."""
    match PurePosixPath(path).parts:
        case ("papers", _, "exhibits", *_):
            return False
        case (top, *_):
            return not untracked or top in WATCHED
        case _:
            return False


def _git(repo: Path, *args: str) -> str:
    """Run git in `repo`, and return its output."""
    git = shutil.which("git")
    if git is None:
        message = "git isn't installed, and provenance records need it (REPRO-9)"
        raise ProvenanceError(message)
    done = subprocess.run(  # noqa: S603 - fixed git commands, built by forge
        [git, "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        message = f"git {args[0]} failed in {repo}: {done.stderr.strip()}"
        raise ProvenanceError(message)
    return done.stdout


def machine(cpuinfo: Path = CPUINFO, meminfo: Path = MEMINFO) -> Machine:
    """Return the machine this process runs on, as its container sees it."""
    name = platform.machine()
    architecture = ARCHITECTURES.get(name)
    if architecture is None:
        message = f"forge runs on amd64 and arm64, not {name!r} (ENV-3)"
        raise ProvenanceError(message)
    cpus = os.process_cpu_count()
    if cpus is None:
        message = "the logical CPUs this process may use can't be counted"
        raise ProvenanceError(message)
    uname = platform.uname()
    return Machine(
        architecture=architecture,
        cpu=cpu_model(_fields(cpuinfo)),
        cpus=cpus,
        memory=memory(_fields(meminfo)),
        os=f"{uname.system} {uname.release}",
    )


def cpu_model(fields: dict[str, str]) -> str:
    """Return the CPU's model from `/proc/cpuinfo`'s first processor's fields.

    Its model name, or, where there's none, as on arm64 in a container, its
    implementer and part codes (decision 0012).
    """
    name = fields.get("model name")
    if name:
        return name
    implementer, part = fields.get("CPU implementer"), fields.get("CPU part")
    if implementer and part:
        return f"implementer {implementer}, part {part}"
    message = "/proc/cpuinfo names no CPU model, implementer or part"
    raise ProvenanceError(message)


def memory(fields: dict[str, str]) -> int:
    """Return the memory in bytes, from `/proc/meminfo`'s `MemTotal`."""
    value = fields.get("MemTotal", "")
    number, _, unit = value.partition(" ")
    if not number.isdigit() or unit != "kB":
        message = f"/proc/meminfo's MemTotal isn't a number of kB: {value!r}"
        raise ProvenanceError(message)
    return int(number) * 1024


def _fields(path: Path) -> dict[str, str]:
    """Return the `name: value` fields of a /proc file, up to its first blank line."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        message = f"{path} can't be read: {error}"
        raise ProvenanceError(message) from error
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if not line.strip():
            break
        name, _, value = line.partition(":")
        fields.setdefault(name.strip(), value.strip())
    return fields


def write_record(path: Path, record: Model) -> None:
    """Write a record as JSON at `path`, whole or not at all (run-directory.md §4).

    It goes to `<name>.tmp-<random>` in the same folder, is flushed to disk,
    then renamed. A record that's already there is never replaced (DATA-3).
    """
    if path.exists():
        message = f"{path} is already there, and records are never replaced"
        raise FileExistsError(message)
    text = record.model_dump_json(indent=2) + "\n"
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f"{path.name}.tmp-", delete=False
    ) as file:
        temporary = Path(file.name)
        try:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            temporary.unlink()
            raise
    temporary.replace(path)
