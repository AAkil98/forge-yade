# SPDX-License-Identifier: MIT
r"""A paper's files: `paper.toml`, and its exhibits' provenance (PAPER-6, REPRO-8).

`papers/<paper>/paper.toml` is written by people and kept in git, so it
carries no version (ARCH-11). `papers/<paper>/exhibits/` holds the built
exhibits, committed so the manuscript compiles without the data store, and
`provenance.json`, which says what each was built from. That record names
its format version; readers refuse a version they don't know (ARCH-11).
Version 1 stopped being a draft on 2026-12-22, with the demo paper's first
exhibits. So did `results/1`, which they cite (decision 0013); its schema's
own text still says "until", since a change there would make them stale.

Exhibits are written as PAPER-2 says, flat in `exhibits/`, each figure and
table named by its exhibit's name:

- a figure: `<name>.pdf`, and `<name>.png` to preview it;
- a table: `<name>.tex`, and `<name>.csv`;
- a value: a LaTeX macro, `\<name>`, in `values.tex`, which every value
  shares.

The record holds no build time, so a build that changes nothing writes the
same bytes.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Annotated, Literal, Self

from pydantic import Field, model_validator

from forge_yade.schemas.base import (
    Digest,
    Model,
    Sha256,
    StudyName,
    Text,
    read_versioned,
)
from forge_yade.schemas.run_directory import Commit, RelativePath

if TYPE_CHECKING:
    from pathlib import Path

Format = Literal["exhibits/1"]

FORMAT: Format = "exhibits/1"
"""The format version this forge writes."""

READS = (FORMAT,)
"""Every format version this forge reads (ARCH-11)."""

PAPER_FILE = "paper.toml"
"""A paper's config, in `papers/<paper>/`."""

EXHIBITS = "exhibits"
"""The folder of a paper's built exhibits, in `papers/<paper>/` (PAPER-6)."""

PROVENANCE_FILE = "provenance.json"
"""What each exhibit was built from, in `exhibits/` (REPRO-8)."""

VALUES_FILE = "values.tex"
"""The LaTeX macros of every value, in `exhibits/` (PAPER-2)."""

Kind = Literal["figure", "table", "value"]
"""What an exhibit is (PAPER-2)."""

SUFFIXES: dict[str, tuple[str, ...]] = {
    "figure": (".pdf", ".png"),
    "table": (".tex", ".csv"),
}
"""The files of a figure or a table, after its name."""

NAMES: dict[str, str] = {
    "figure": r"[a-z0-9]+(-[a-z0-9]+)*",
    "table": r"[a-z0-9]+(-[a-z0-9]+)*",
    "value": r"[A-Za-z]+",
}
"""What an exhibit's name may be, by kind: a file name, or a LaTeX macro's."""

FileChecksums = Annotated[dict[RelativePath, Sha256], Field(min_length=1)]

_NAME = r"^[a-z0-9]+(-[a-z0-9]+)*$"

PaperName = Annotated[str, Field(pattern=_NAME)]
"""A paper's name: its folder in `papers/` (PAPER-6)."""

JournalName = Annotated[str, Field(pattern=_NAME)]
"""A journal's name, which names its style file (PAPER-3)."""


# `paper.toml`: PAPER-6, PAPER-8 and PAPER-9.


class AllowedNumber(Model):
    """A number with its unit that the manuscript may type (PAPER-8)."""

    text: Text
    """The number and its unit as the manuscript writes them, such as `100 mm`."""

    reason: Text
    """Why it isn't a result, such as the test standard that sets it."""


class PaperConfig(Model):
    """`papers/<paper>/paper.toml`: the paper's style and what it cites (PAPER-6)."""

    journal: JournalName
    """The journal whose style the figures use (PAPER-3)."""

    studies: Annotated[list[StudyName], Field(min_length=1)]
    """The studies the paper cites, by name."""

    allowed_numbers: list[AllowedNumber] = Field(default_factory=list)
    """Numbers with units the manuscript may type, which `forge paper check`
    would otherwise flag as possibly copied results (PAPER-8)."""

    doi: Annotated[str, Field(pattern=r"^10\.[0-9]{4,9}/\S+$")] | None = None
    """The DOI reserved for the paper's archive. `forge release` writes it,
    for the authors to commit; it's absent until then (PAPER-9, PAPER-12)."""

    @model_validator(mode="after")
    def _each_once(self) -> Self:
        if len(set(self.studies)) < len(self.studies):
            message = "each study is listed once"
            raise ValueError(message)
        texts = [number.text for number in self.allowed_numbers]
        if len(set(texts)) < len(texts):
            message = "each allowed number is listed once"
            raise ValueError(message)
        return self


# The exhibits' `provenance.json`: REPRO-8 and PAPER-8.


class ResultsRead(Model):
    """A study's results that an exhibit read (decision 0013)."""

    study: StudyName
    """The study: its results are in `results/<study>/<results-id>/`."""

    files: FileChecksums
    """The files read, with their checksums."""


class Read(Model):
    """What an exhibit was built from: runs and results, by ID and checksum."""

    runs: dict[Sha256, FileChecksums] = Field(default_factory=dict)
    """For each run, by ID, the files read from its directory."""

    results: dict[Sha256, ResultsRead] = Field(default_factory=dict)
    """For each study's results, by results ID, the files read."""

    @model_validator(mode="after")
    def _something(self) -> Self:
        if not self.runs and not self.results:
            message = "an exhibit is built from runs or results"
            raise ValueError(message)
        return self


class Exhibit(Model):
    """A figure, table or value, and what it was built from (REPRO-8)."""

    name: Text
    """A figure's or table's file name, without suffix, such as
    `stress-strain`; a value's macro, without its backslash, such as
    `peakStressMean`."""

    kind: Kind
    """What it is."""

    read: Read
    """What it was built from."""

    @model_validator(mode="after")
    def _named_for_its_kind(self) -> Self:
        if not re.fullmatch(NAMES[self.kind], self.name):
            message = (
                f"not a {self.kind}'s name: a value is named by its macro, in"
                " letters only; a figure or table in lowercase words joined by -"
            )
            raise ValueError(message)
        return self

    def files(self) -> tuple[str, ...]:
        """Return the files it is written to, in `exhibits/`."""
        if self.kind == "value":
            return (VALUES_FILE,)
        return tuple(f"{self.name}{suffix}" for suffix in SUFFIXES[self.kind])


class ExhibitsProvenance(Model):
    """`exhibits/provenance.json`: what a paper's exhibits were built from."""

    format: Format
    """The format version."""

    paper: PaperName
    """The paper: its folder in `papers/`."""

    commit: Commit
    """The commit of the code that built them. Exhibits are built only from
    committed code (REPRO-9, PAPER-7)."""

    fingerprint: Sha256
    """The fingerprint of the code that builds exhibits: the paper's
    `exhibits.py`, `forge_yade.exhibits`, `forge_yade.analysis` and the
    journal's style file (PAPER-8)."""

    environment: Digest
    """The environment ID: the image that built them."""

    files: FileChecksums
    """Every file in `exhibits/` but this one, with its checksum, so that a
    file edited by hand is found (PAPER-8)."""

    exhibits: Annotated[list[Exhibit], Field(min_length=1)]
    """Each exhibit, with what it was built from."""

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        names = [exhibit.name for exhibit in self.exhibits]
        if len(set(names)) < len(names):
            message = "each exhibit is listed once"
            raise ValueError(message)
        written = {name for exhibit in self.exhibits for name in exhibit.files()}
        if written != set(self.files):
            message = "files must be exactly the exhibits' files"
            raise ValueError(message)
        return self


def read(path: Path, shown: str | None = None) -> ExhibitsProvenance:
    """Read a paper's `exhibits/provenance.json` (ARCH-11).

    A format version this forge doesn't read is refused first, with the
    file and the version named, before anything else is checked.
    """
    return read_versioned(path, ExhibitsProvenance, READS, shown)
