# SPDX-License-Identifier: MIT
"""Claims and attempts: who holds a packing or run, and what earlier tries left.

The contract is docs/interfaces/run-directory.md §3 to §5:

- a launcher claims a directory by making `.claim/` with `mkdir`, which
  succeeds for exactly one caller, and touches `.claim/heartbeat` every
  60 s while it holds it;
- a claim whose heartbeat is older than 15 minutes is abandoned. Its age is
  measured against a file the checking launcher makes in the store's folder
  of such directories, so both times come from that file system's clock;
- a launcher takes an abandoned claim over by renaming it to
  `.claim-broken-<time>`, where the time is the abandoned heartbeat's, in
  nanoseconds. Two launchers taking over the same claim pick the same name,
  and a folder can't be renamed onto one that isn't empty, so only the
  first wins: the second's rename fails, even on the first's new claim. The
  launcher writes `taken-over` into the claim first, so it's never empty;
- before running, a launcher sets what earlier attempts left aside, in
  `attempts/<n>/`.
"""

from __future__ import annotations

import os
import shutil
import socket
import tempfile
import threading
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Self

from forge_yade.schemas.run_directory import FORMAT, Claim

if TYPE_CHECKING:
    from pathlib import Path

CLAIM = ".claim"
"""The claim's folder: present only while a launcher holds the directory."""

OWNER_FILE = "owner.json"
"""Who holds the claim, in the claim's folder."""

HEARTBEAT_FILE = "heartbeat"
"""The file the holder touches, in the claim's folder."""

BROKEN = ".claim-broken-"
"""How an abandoned claim's folder is renamed, followed by its last heartbeat."""

TAKEN_OVER_FILE = "taken-over"
"""Written into an abandoned claim before renaming it, so its folder isn't empty."""

ATTEMPTS = "attempts"
"""Where earlier attempts are set aside, each in a numbered folder (§5)."""

CHECKPOINT = "checkpoint"
"""A run's checkpoints, present only until it completes (EXP-12)."""

HEARTBEAT_EVERY = 60.0
"""Seconds between heartbeats (run-directory.md §3, §7)."""

ABANDONED_AFTER = 15 * 60.0
"""Seconds without a heartbeat after which a claim is abandoned (§3, §7)."""


def claim(directory: Path) -> bool:
    """Claim a packing or run directory, made if need be; return whether we hold it.

    Inside the claim go `owner.json` and the first heartbeat.
    """
    directory.mkdir(parents=True, exist_ok=True)
    try:
        (directory / CLAIM).mkdir()
    except FileExistsError:
        return False
    owner = Claim(
        format=FORMAT,
        host=socket.gethostname(),
        pid=os.getpid(),
        slurm_job=_slurm("SLURM_ARRAY_JOB_ID") or _slurm("SLURM_JOB_ID"),
        slurm_array_task=_slurm("SLURM_ARRAY_TASK_ID"),
        claimed=datetime.now(UTC),
    )
    text = owner.model_dump_json(indent=2) + "\n"
    (directory / CLAIM / OWNER_FILE).write_text(text, encoding="utf-8")
    beat(directory)
    return True


def _slurm(name: str) -> int | None:
    """Return a SLURM job's or task's number from the environment, if any."""
    value = os.environ.get(name, "")
    return int(value) if value.isdigit() else None


def beat(directory: Path) -> None:
    """Touch the heartbeat of a claim we hold."""
    (directory / CLAIM / HEARTBEAT_FILE).touch()


def abandoned(directory: Path) -> int | None:
    """Return the last heartbeat of the directory's claim, if it's abandoned.

    The time is in nanoseconds, by the store's clock. None if the directory
    has no claim, or its holder beat in the last 15 minutes. A claim made
    by a launcher that stopped before its first heartbeat counts from when
    its folder was made.
    """
    folder = directory / CLAIM
    try:
        last = (folder / HEARTBEAT_FILE).stat().st_mtime_ns
    except FileNotFoundError:
        try:
            last = folder.stat().st_mtime_ns
        except FileNotFoundError:
            return None
    now = _store_time(directory.parent)
    return last if now - last > ABANDONED_AFTER * 1e9 else None


def _store_time(folder: Path) -> int:
    """Return the time now, in nanoseconds, by the clock of `folder`'s file system."""
    with tempfile.NamedTemporaryFile(dir=folder, prefix=".clock-") as file:
        return os.fstat(file.fileno()).st_mtime_ns


def take_over(directory: Path, last: int) -> bool:
    """Take over an abandoned claim whose last heartbeat was `last`.

    Returns whether we now hold the directory. Only one launcher can rename
    the claim to `.claim-broken-<last>`, since that folder is never empty: we
    write into the claim before renaming it (decision 0027). If we're late, and
    the claim is already another launcher's, the file does it no harm.
    """
    held = directory / CLAIM
    try:
        (held / TAKEN_OVER_FILE).touch()
        held.rename(directory / f"{BROKEN}{last}")
    except OSError:
        return False
    return claim(directory)


def release(directory: Path) -> None:
    """Remove our claim, leaving everything else as it is."""
    shutil.rmtree(directory / CLAIM)


def finish(directory: Path) -> None:
    """Tidy a complete directory: checkpoints, broken claims, then our claim (§4)."""
    shutil.rmtree(directory / CHECKPOINT, ignore_errors=True)
    for path in directory.iterdir():
        if path.name.startswith(BROKEN):
            shutil.rmtree(path)
    shutil.rmtree(directory / CLAIM, ignore_errors=True)


def set_aside(directory: Path) -> int:
    """Move what earlier attempts left into `attempts/<n>/`; return how many there are.

    Everything but the claims and `attempts/` moves. Attempts are numbered
    from 1, and kept until `forge clean` (DATA-4).
    """
    attempts = directory / ATTEMPTS
    left = [
        path
        for path in directory.iterdir()
        if path.name not in {CLAIM, ATTEMPTS} and not path.name.startswith(BROKEN)
    ]
    if left:
        target = attempts / str(len(_attempts(attempts)) + 1)
        target.mkdir(parents=True)
        for path in left:
            path.rename(target / path.name)
    return len(_attempts(attempts))


def _attempts(attempts: Path) -> list[Path]:
    """Return the numbered attempts kept in `attempts`."""
    if not attempts.is_dir():
        return []
    return [path for path in attempts.iterdir() if path.name.isdigit()]


class Heartbeat:
    """Touches the heartbeat of every claim we hold, every 60 s, from a thread."""

    def __init__(self, every: float = HEARTBEAT_EVERY) -> None:
        """Make the heartbeat; it beats once started, until stopped."""
        self._every = every
        self._held: set[Path] = set()
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="heartbeat", daemon=True)

    def __enter__(self) -> Self:
        """Start beating."""
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        """Stop beating."""
        self._stop.set()
        self._thread.join()

    def hold(self, directory: Path) -> None:
        """Beat for a claim we now hold."""
        with self._lock:
            self._held.add(directory)

    def drop(self, directory: Path) -> None:
        """Stop beating for a claim, before releasing it."""
        with self._lock:
            self._held.discard(directory)

    def _run(self) -> None:
        while not self._stop.wait(self._every):
            with self._lock:
                held = list(self._held)
            for directory in held:
                try:
                    beat(directory)
                except OSError:
                    continue
