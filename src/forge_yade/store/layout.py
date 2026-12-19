# SPDX-License-Identifier: MIT
"""Making a data store, and checking a folder is one before using it (DATA-15).

The contract is docs/interfaces/data-store.md. The container sees a store
only at its mount point, not at its path on the host, so messages name it
as `shown`, such as the setting that gives the path.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from forge_yade.schemas.base import FormatError, read_versioned
from forge_yade.schemas.data_store import (
    FOLDERS,
    FORMAT,
    READS,
    STORE_FILE,
    StoreFile,
)

if TYPE_CHECKING:
    from pathlib import Path

# store.json is written here first, then renamed: hidden, so a leftover from
# an interrupted init is ignored like any hidden entry (contract §3).
TEMPORARY = f".{STORE_FILE}.tmp"


class StoreError(Exception):
    """A folder forge can't use as a data store; the message says why."""


def open_store(root: Path, shown: str) -> StoreFile:
    """Check that `root` is a data store this forge reads, before using it.

    Every command that uses a store calls this first (contract §4).
    """
    path = root / STORE_FILE
    if not path.is_file():
        message = (
            f"{shown} isn't a data store: it has no {STORE_FILE}."
            " To make it one, run ./forge store init"
        )
        raise StoreError(message)
    try:
        return read_versioned(path, StoreFile, READS, f"{STORE_FILE} in {shown}")
    except FormatError as error:
        raise StoreError(str(error)) from error


def init_store(root: Path, shown: str, now: datetime | None = None) -> bool:
    """Make a data store in `root`; return False if it was one already.

    `root` must exist and hold nothing but hidden entries and empty folders of
    the layout (contract §3). `now` is the time to record, by default the
    current one.
    """
    if (root / STORE_FILE).exists() or (root / STORE_FILE).is_symlink():
        open_store(root, shown)
        return False
    if not root.is_dir():
        message = f"{shown} isn't a folder"
        raise StoreError(message)
    for entry in sorted(root.iterdir()):
        if not (entry.name.startswith(".") or _empty_folder_of_the_layout(entry)):
            message = (
                f"{shown} isn't empty: it holds {entry.name}."
                " A data store is made only in an empty folder"
            )
            raise StoreError(message)
    for name in FOLDERS:
        (root / name).mkdir(exist_ok=True)
    created = (now or datetime.now(UTC)).astimezone(UTC).replace(microsecond=0)
    _write_last(root, StoreFile(format=FORMAT, created=created))
    return True


def _empty_folder_of_the_layout(entry: Path) -> bool:
    return (
        entry.name in FOLDERS
        and entry.is_dir()
        and not entry.is_symlink()
        and not any(entry.iterdir())
    )


def _write_last(root: Path, content: StoreFile) -> None:
    """Write store.json through a renamed temporary file, so it's whole or absent."""
    temporary = root / TEMPORARY
    text = content.model_dump_json(indent=2) + "\n"
    with temporary.open("w", encoding="utf-8") as file:
        file.write(text)
        file.flush()
        os.fsync(file.fileno())
    temporary.replace(root / STORE_FILE)
