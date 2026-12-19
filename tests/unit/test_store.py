# SPDX-License-Identifier: MIT
"""Unit tests of data stores: making one, and checking a folder is one.

They cover src/forge_yade/store/layout.py and schemas/data_store.py on
temporary folders, as docs/interfaces/data-store.md §6 lists them, and read
the examples in tests/examples/data-store/, one folder per layout version
that forge reads (ARCH-11). The examples' values are made up.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.schemas.data_store import FOLDERS, FORMAT, READS, STORE_FILE
from forge_yade.store import layout
from forge_yade.store.layout import StoreError, init_store, open_store

if TYPE_CHECKING:
    from collections.abc import Callable

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "data-store"

# How messages name the store in these tests, as cli.py names it by its setting.
SHOWN = "the test's store"

NOW = datetime(2026, 12, 19, 16, 5, 0, 250_000, tzinfo=UTC)
CREATED = "2026-12-19T16:05:00Z"
VALID: dict[str, Any] = {"format": FORMAT, "created": CREATED}

# Contents of store.json that forge must refuse, each named.
INVALID: list[tuple[str, bytes | dict[str, Any]]] = [
    ("not JSON", b'{"format": "data-store/1", '),
    ("not an object", b'["data-store/1"]'),
    ("no version", {"created": CREATED}),
    ("a later version", {**VALID, "format": "data-store/2"}),
    ("another format", {**VALID, "format": "run-directory/1"}),
    ("an unknown key", {**VALID, "id": "mac"}),
    ("no time", {"format": FORMAT}),
    ("a time as a number", {**VALID, "created": 1_766_160_300}),
    ("a time without its zone", {**VALID, "created": "2026-12-19T16:05:00"}),
    ("a time not in UTC", {**VALID, "created": "2026-12-19T18:05:00+02:00"}),
    ("a time to the microsecond", {**VALID, "created": "2026-12-19T16:05:00.5Z"}),
]


def snapshot(root: Path) -> dict[str, bytes | None]:
    """Return every entry under `root`, with each file's bytes; None for others."""
    return {
        path.relative_to(root).as_posix(): (
            path.read_bytes() if path.is_file() and not path.is_symlink() else None
        )
        for path in sorted(root.rglob("*"))
    }


def write_store_file(root: Path, content: bytes | dict[str, Any]) -> None:
    """Write a store.json into `root`, as bytes or as JSON."""
    raw = content if isinstance(content, bytes) else json.dumps(content).encode()
    (root / STORE_FILE).write_bytes(raw)


@pytest.mark.req("ARCH-11", "ARCH-10")
def test_every_version_forge_reads_has_an_example_it_reads(tmp_path: Path) -> None:
    """So no layout version forge still reads goes untried."""
    versions = {version.rsplit("/", 1)[1] for version in READS}
    assert {path.name for path in EXAMPLES.iterdir()} == versions
    for version in versions:
        example = (EXAMPLES / version / STORE_FILE).read_bytes()
        (tmp_path / version).mkdir()
        write_store_file(tmp_path / version, example)
        assert open_store(tmp_path / version, SHOWN).format == f"data-store/{version}"


@pytest.mark.req("DATA-15")
def test_init_makes_a_store_in_an_empty_folder(tmp_path: Path) -> None:
    """store.json and the layout's folders, and nothing else (contract §1, §2)."""
    assert init_store(tmp_path, SHOWN, NOW) is True
    assert set(snapshot(tmp_path)) == {STORE_FILE, *FOLDERS}
    made = open_store(tmp_path, SHOWN)
    assert (made.format, made.created) == (FORMAT, NOW.replace(microsecond=0))


@pytest.mark.req("DATA-15")
def test_init_records_its_time_in_utc_to_the_second(tmp_path: Path) -> None:
    """Whatever the clock's zone, store.json holds UTC (contract §2)."""
    paris = NOW.astimezone(timezone(timedelta(hours=1)))
    init_store(tmp_path, SHOWN, paris)
    written = json.loads((tmp_path / STORE_FILE).read_text(encoding="utf-8"))
    assert written == VALID


@pytest.mark.req("DATA-15")
def test_init_ignores_hidden_entries(tmp_path: Path) -> None:
    """Such as the .DS_Store that macOS's Finder leaves in folders it opens."""
    (tmp_path / ".DS_Store").write_bytes(b"finder")
    (tmp_path / ".hidden").mkdir()
    assert init_store(tmp_path, SHOWN, NOW) is True
    assert (tmp_path / ".DS_Store").read_bytes() == b"finder"
    assert set(snapshot(tmp_path)) == {STORE_FILE, *FOLDERS, ".DS_Store", ".hidden"}


@pytest.mark.req("DATA-15")
@pytest.mark.parametrize(
    ("entry", "make"),
    [
        ("notes.txt", lambda root: (root / "notes.txt").write_text("mine")),
        ("photos", lambda root: (root / "photos").mkdir()),
        ("runs", lambda root: (root / "runs").mkdir() or (root / "runs" / "x").touch()),
        ("results", lambda root: (root / "results").write_text("a file")),
        ("lab", lambda root: (root / "lab").symlink_to(root.parent)),
    ],
    ids=[
        "a file",
        "a folder",
        "a layout folder that isn't empty",
        "a file named like a layout folder",
        "a link named like a layout folder",
    ],
)
def test_init_refuses_a_folder_that_isnt_empty_and_changes_nothing(
    tmp_path: Path, entry: str, make: Callable[[Path], object]
) -> None:
    """A wrong path in forge.local.env must not become a store (decision 0010)."""
    root = tmp_path / "store"
    root.mkdir()
    make(root)
    before = snapshot(root)
    with pytest.raises(StoreError, match=f"^{SHOWN} isn't empty: it holds {entry}"):
        init_store(root, SHOWN, NOW)
    assert snapshot(root) == before


@pytest.mark.req("DATA-15")
def test_init_refuses_a_path_that_isnt_a_folder(tmp_path: Path) -> None:
    """The forge script checks this first, but init doesn't rely on it."""
    (tmp_path / "file").write_text("not a folder")
    with pytest.raises(StoreError, match="isn't a folder"):
        init_store(tmp_path / "file", SHOWN, NOW)


@pytest.mark.req("DATA-15")
def test_init_on_a_store_changes_nothing(tmp_path: Path) -> None:
    """So the one-time setup can be run twice (contract §3)."""
    init_store(tmp_path, SHOWN, NOW)
    (tmp_path / "runs" / "a-run").mkdir()
    before = snapshot(tmp_path)
    assert init_store(tmp_path, SHOWN, NOW + timedelta(days=1)) is False
    assert snapshot(tmp_path) == before


@pytest.mark.req("DATA-15")
def test_an_interrupted_init_leaves_no_store_and_init_completes_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """store.json is written last, whole or not at all (contract §3)."""

    def crash(*_: object) -> None:
        message = "the machine stopped"
        raise OSError(message)

    with monkeypatch.context() as patched:
        patched.setattr(Path, "replace", crash)
        with pytest.raises(OSError, match="the machine stopped"):
            init_store(tmp_path, SHOWN, NOW)
    assert (tmp_path / layout.TEMPORARY).is_file()
    with pytest.raises(StoreError, match="isn't a data store"):
        open_store(tmp_path, SHOWN)
    assert init_store(tmp_path, SHOWN, NOW) is True
    assert set(snapshot(tmp_path)) == {STORE_FILE, *FOLDERS}


@pytest.mark.req("DATA-15")
def test_a_folder_without_store_json_isnt_a_store(tmp_path: Path) -> None:
    """The message says how to make one (contract §4)."""
    for name in FOLDERS:
        (tmp_path / name).mkdir()
    with pytest.raises(StoreError) as refused:
        open_store(tmp_path, SHOWN)
    assert str(refused.value) == (
        f"{SHOWN} isn't a data store: it has no store.json."
        " To make it one, run ./forge store init"
    )


@pytest.mark.req("DATA-15", "ARCH-11")
@pytest.mark.parametrize("content", [pytest.param(c, id=n) for n, c in INVALID])
def test_an_invalid_store_json_is_refused_and_init_changes_nothing(
    tmp_path: Path, content: bytes | dict[str, Any]
) -> None:
    """Before anything else in the store is read or written (contract §4)."""
    write_store_file(tmp_path, content)
    before = snapshot(tmp_path)
    with pytest.raises(StoreError, match=f"^store.json in {SHOWN}: "):
        open_store(tmp_path, SHOWN)
    with pytest.raises(StoreError, match=f"^store.json in {SHOWN}: "):
        init_store(tmp_path, SHOWN, NOW)
    assert snapshot(tmp_path) == before


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize(
    "version", ["data-store/2", "data-store/0", "run-directory/1", None]
)
def test_an_unknown_version_is_named_with_the_versions_forge_reads(
    tmp_path: Path, version: str | None
) -> None:
    """Checked before anything else in the file."""
    write_store_file(tmp_path, {"format": version, "created": "not even a time"})
    with pytest.raises(StoreError) as refused:
        open_store(tmp_path, SHOWN)
    assert str(refused.value) == (
        f"store.json in {SHOWN}: unknown format {version!r}; this forge reads {FORMAT}"
    )


@pytest.mark.req("DATA-15")
def test_messages_name_the_store_as_shown_and_never_its_path(tmp_path: Path) -> None:
    """The container's path isn't the host's, so it would mislead (contract §4)."""
    messages: list[str] = []
    for content in (None, b"{", {**VALID, "id": "mac"}):
        root = tmp_path / f"case-{len(messages)}"
        root.mkdir()
        if content is not None:
            write_store_file(root, content)
        with pytest.raises(StoreError) as refused:
            open_store(root, SHOWN)
        messages.append(str(refused.value))
    assert all(SHOWN in m and str(tmp_path) not in m for m in messages)
