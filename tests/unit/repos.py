# SPDX-License-Identifier: MIT
"""Git repos made for the tests, in temporary folders."""

from __future__ import annotations

import shutil
import subprocess
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


def git(repo: Path, *args: str) -> str:
    """Run git in a test repo, and return its output."""
    executable = shutil.which("git")
    assert executable is not None, "git isn't installed"
    done = subprocess.run(  # noqa: S603 - arguments built by the tests
        [executable, "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return done.stdout


def commit(repo: Path, name: str, text: str) -> None:
    """Write a file into a test repo, and commit it."""
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    git(repo, "add", name)
    git(
        repo,
        *("-c", "user.name=forge", "-c", "user.email=forge@example.invalid"),
        *("commit", "-q", "--no-gpg-sign", "-m", f"add {name}"),
    )


def make_repo(path: Path) -> Path:
    """Make a new git repo at `path`, with one commit, and return it."""
    path.mkdir()
    git(path, "init", "-q")
    commit(path, "README.md", "A test repo.\n")
    return path


def commit_all(repo: Path) -> None:
    """Commit every file in a test repo."""
    git(repo, "add", "--all")
    git(
        repo,
        *("-c", "user.name=forge", "-c", "user.email=forge@example.invalid"),
        *("commit", "-q", "--no-gpg-sign", "-m", "add every file"),
    )
