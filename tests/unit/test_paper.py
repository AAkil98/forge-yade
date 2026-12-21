# SPDX-License-Identifier: MIT
"""Unit tests of a paper's files: `paper.toml` and its exhibits' provenance.

They cover src/forge_yade/schemas/paper.py. They read the example paper in
tests/examples/papers/, and the example exhibits in tests/examples/exhibits/,
one folder per format version that forge reads (ARCH-11). The exhibits are
made up: a figure from three runs of the example results, and a table and a
value from those results.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

import pytest

from forge_yade.config.files import ConfigError
from forge_yade.config.files import read as read_config
from forge_yade.schemas.base import FormatError
from forge_yade.schemas.paper import (
    PAPER_FILE,
    PROVENANCE_FILE,
    READS,
    SUFFIXES,
    PaperConfig,
    read,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    Change = Callable[[dict[str, Any]], object]
    """A change made in place to a record."""

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
EXHIBITS = EXAMPLES / "exhibits"
V1 = EXHIBITS / "1"
PAPER = EXAMPLES / "papers" / "demo" / PAPER_FILE


def provenance() -> dict[str, Any]:
    """Return the version-1 example's `provenance.json`, as data."""
    data: dict[str, Any] = json.loads(
        (V1 / PROVENANCE_FILE).read_text(encoding="utf-8")
    )
    return data


def written(tmp_path: Path, data: object) -> Path:
    """Write data as a `provenance.json`, and return its path."""
    path = tmp_path / PROVENANCE_FILE
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def paper(tmp_path: Path, text: str) -> PaperConfig:
    """Read the example `paper.toml` with `text` added at its end."""
    path = tmp_path / PAPER_FILE
    path.write_text(PAPER.read_text(encoding="utf-8") + text, encoding="utf-8")
    return read_config(path, PaperConfig, PAPER_FILE)


# The exhibits' provenance: reading, ARCH-10 and ARCH-11.


@pytest.mark.req("ARCH-10", "ARCH-11")
def test_the_example_reads() -> None:
    """Consumers read what the format says producers write."""
    found = read(V1 / PROVENANCE_FILE)
    assert [(e.name, e.kind) for e in found.exhibits] == [
        ("stress-strain", "figure"),
        ("metrics", "table"),
        ("peakStressMean", "value"),
    ]


@pytest.mark.req("ARCH-11")
def test_every_version_forge_reads_has_its_examples() -> None:
    """So no version forge still reads goes untried."""
    versions = {version.rsplit("/", 1)[1] for version in READS}
    assert {path.name for path in EXHIBITS.iterdir()} == versions


@pytest.mark.req("ARCH-11")
@pytest.mark.parametrize("version", ["exhibits/2", "exhibits/0", "results/1", None])
def test_an_unknown_version_is_refused_with_the_file_and_version(
    tmp_path: Path, version: str | None
) -> None:
    """Before anything else in the file is checked."""
    data = provenance()
    if version is None:
        del data["format"]
    else:
        data["format"] = version
    path = written(tmp_path, data)
    with pytest.raises(FormatError) as refused:
        read(path)
    assert str(refused.value).startswith(f"{path}: unknown format {version!r}")


# What each exhibit was built from: REPRO-8.


@pytest.mark.req("REPRO-8")
@pytest.mark.parametrize("key", ["commit", "fingerprint", "environment"])
def test_the_record_names_the_code_and_environment(tmp_path: Path, key: str) -> None:
    """The code version, the exhibit code's fingerprint, and the image."""
    data = provenance()
    del data[key]
    with pytest.raises(FormatError, match=rf"{key}\n  Field required"):
        read(written(tmp_path, data))


@pytest.mark.req("REPRO-8")
@pytest.mark.parametrize(
    ("change", "message"),
    [
        (
            lambda d: d["exhibits"][0].update(read={}),
            "an exhibit is built from runs or results",
        ),
        (
            lambda d: d["exhibits"][1].update(read={"runs": {}, "results": {}}),
            "an exhibit is built from runs or results",
        ),
        (
            lambda d: d["exhibits"][0]["read"]["runs"].update({"0" * 64: {}}),
            "at least 1 item",
        ),
        (
            lambda d: d["exhibits"][0]["read"]["runs"].update(
                {"not-a-run-id": {"series.csv": "0" * 64}}
            ),
            "String should match pattern",
        ),
        (
            lambda d: next(iter(d["exhibits"][1]["read"]["results"].values())).pop(
                "study"
            ),
            "Field required",
        ),
        (
            lambda d: d["exhibits"].append(d["exhibits"][0]),
            "each exhibit is listed once",
        ),
        (lambda d: d.update(exhibits=[]), "at least 1 item"),
        (lambda d: d.update(built="2026-12-21T12:00:00Z"), "Extra inputs"),
    ],
)
def test_each_exhibit_names_what_it_was_built_from(
    tmp_path: Path, change: Change, message: str
) -> None:
    """Runs and results, by ID and checksum of each file read; no build time."""
    data = provenance()
    change(data)
    with pytest.raises(FormatError, match=message):
        read(written(tmp_path, data))


@pytest.mark.req("PAPER-2")
@pytest.mark.parametrize(
    ("index", "name", "accepted"),
    [
        (0, "stress", True),
        (2, "stress", True),
        (0, "peakStressMean", False),
        (1, "metrics_table", False),
        (2, "peak-stress-mean", False),
        (2, "peakStress2", False),
    ],
)
def test_an_exhibit_is_named_as_its_kind_is_written(
    tmp_path: Path, index: int, name: str, *, accepted: bool
) -> None:
    """A figure or table names its files; a value names its LaTeX macro."""
    data = provenance()
    exhibit = data["exhibits"][index]
    for suffix in SUFFIXES.get(exhibit["kind"], ()):
        checksum = data["files"].pop(f"{exhibit['name']}{suffix}")
        data["files"][f"{name}{suffix}"] = checksum
    exhibit["name"] = name
    if accepted:
        assert read(written(tmp_path, data)).exhibits[index].name == name
    else:
        with pytest.raises(FormatError, match="name: a value is named by its macro"):
            read(written(tmp_path, data))


# Files edited by hand: PAPER-8.


@pytest.mark.req("PAPER-8")
@pytest.mark.parametrize(
    ("change"),
    [
        lambda d: d["files"].pop("stress-strain.png"),
        lambda d: d["files"].pop("values.tex"),
        lambda d: d["files"].update({"notes.txt": "0" * 64}),
        lambda d: d["exhibits"].pop(1),
    ],
)
def test_the_files_are_exactly_the_exhibits(tmp_path: Path, change: Change) -> None:
    """Every file in exhibits/ has a checksum, so a hand edit can't go unseen."""
    data = provenance()
    change(data)
    with pytest.raises(FormatError, match="files must be exactly the exhibits' files"):
        read(written(tmp_path, data))


@pytest.mark.req("PAPER-8", "ARCH-10")
def test_the_examples_checksums_are_its_files() -> None:
    """As written: `forge paper check` compares them with the files."""
    files = read(V1 / PROVENANCE_FILE).files
    assert {path.name for path in V1.iterdir()} == {*files, PROVENANCE_FILE}
    for name, checksum in files.items():
        assert hashlib.sha256((V1 / name).read_bytes()).hexdigest() == checksum


# `paper.toml`: PAPER-6, PAPER-8 and PAPER-9.


@pytest.mark.req("PAPER-6")
def test_the_example_paper_names_its_journal_and_studies(tmp_path: Path) -> None:
    """Its numbers allowed, each with its reason, and no DOI before release."""
    found = paper(tmp_path, "")
    assert found.journal == "example-journal"
    assert found.studies == ["rate-check"]
    assert [n.text for n in found.allowed_numbers] == ["100 mm"]
    assert found.doi is None


@pytest.mark.req("PAPER-9", "PAPER-12")
def test_a_reserved_doi_is_kept(tmp_path: Path) -> None:
    """`forge release` writes it, for the authors to commit."""
    doi = "10.5281/zenodo.1234567"
    text = PAPER.read_text(encoding="utf-8").replace(
        'studies = ["rate-check"]\n', f'studies = ["rate-check"]\ndoi = "{doi}"\n'
    )
    path = tmp_path / PAPER_FILE
    path.write_text(text, encoding="utf-8")
    assert read_config(path, PaperConfig, PAPER_FILE).doi == doi


@pytest.mark.req("PAPER-6", "PAPER-8")
@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('\n[[allowed_numbers]]\ntext = "100 mm"\nreason = "again"\n', "listed once"),
        ('\n[[allowed_numbers]]\ntext = "3.9 MPa"\n', "reason: Field required"),
    ],
)
def test_a_bad_paper_is_refused(tmp_path: Path, text: str, message: str) -> None:
    """Each allowed number once, with its reason."""
    with pytest.raises(ConfigError, match=message):
        paper(tmp_path, text)


@pytest.mark.req("PAPER-6", "PAPER-9")
@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        (
            'studies = ["rate-check"]',
            'studies = ["rate-check", "rate-check"]',
            "listed once",
        ),
        ('studies = ["rate-check"]', "studies = []", "at least 1 item"),
        (
            'journal = "example-journal"',
            'journal = "Example Journal"',
            "journal: String",
        ),
        (
            'studies = ["rate-check"]',
            'studies = ["rate-check"]\ndoi = "zenodo.1"',
            "doi: String",
        ),
        (
            'journal = "example-journal"',
            'version = 1\njournal = "example-journal"',
            "version: Extra",
        ),
    ],
)
def test_a_bad_value_is_refused(
    tmp_path: Path, old: str, new: str, message: str
) -> None:
    """Studies once each, names as forge writes them, DOIs as DOIs, no unknown keys."""
    path = tmp_path / PAPER_FILE
    path.write_text(
        PAPER.read_text(encoding="utf-8").replace(old, new), encoding="utf-8"
    )
    with pytest.raises(ConfigError, match=message):
        read_config(path, PaperConfig, PAPER_FILE)
