# SPDX-License-Identifier: MIT
"""Checking a paper: `forge paper check` (PAPER-8, decision 0020).

Exhibits are stale once what they were built from, or the code that builds
them, has changed. Both are known without a data store: a run's ID follows
from the study's configs, the simulation code and the environment, and a
results ID from the runs' and the analysis code. The environment is the one
the exhibits record, since a study keeps the one it ran in (ENV-4).

An exhibit was edited by hand when its file no longer has the checksum that
its build recorded.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from forge_yade.exhibits.build import SCRIPT
from forge_yade.provenance.fingerprint import (
    PACKAGE,
    analysis_fingerprint,
    exhibits_files,
    exhibits_fingerprint,
    shown_files,
)
from forge_yade.provenance.records import ProvenanceError, changed_since
from forge_yade.publishing.numbers import is_typed, typed_numbers
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.paper import EXHIBITS, PAPER_FILE, PROVENANCE_FILE, read
from forge_yade.schemas.results import ResultsIdentity, ResultsRun, ResultsVariation

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path

    from forge_yade.exhibits.build import Paper
    from forge_yade.schemas.paper import Exhibit, ExhibitsProvenance
    from forge_yade.schemas.plugins import KindOfTest

SHORT_COMMIT = 7
"""How many hex digits of a commit messages show."""

BUILD = "build"
"""The folder of a paper's compiled manuscript, which holds no source."""


@dataclass(frozen=True)
class CurrentStudy:
    """A study as its configs and the code define it now."""

    name: str
    """The study's name: its folder in `studies/`."""

    kind: KindOfTest
    """Its protocol's kind of test."""

    variations: tuple[tuple[str, tuple[tuple[int, str], ...]], ...]
    """Each variation's name, and its runs: replicate and ID."""


def built_exhibits(paper: Paper) -> ExhibitsProvenance | None:
    """Return the record of a paper's exhibits, or None if none are built."""
    path = paper.folder / EXHIBITS / PROVENANCE_FILE
    if not path.is_file():
        return None
    return read(path, f"{paper.name}/{EXHIBITS}/{PROVENANCE_FILE}")


def check_exhibits(
    paper: Paper,
    record: ExhibitsProvenance,
    studies: Sequence[CurrentStudy],
    repo: Path,
    package: Path = PACKAGE,
) -> list[str]:
    """Return each of a paper's exhibits' problems; none if they're current.

    `studies` are those the paper cites, planned in the environment that the
    exhibits record.
    """
    problems = _edited(paper, record)
    if record.paper != paper.name:
        problems.append(f"its exhibits were built for the paper {record.paper!r}")
    kinds = {study.kind.name: study.kind for study in studies}
    problems += _code_changed(paper, record, list(kinds.values()), repo, package)
    results = {
        study.name: _results_id(study, record.environment, package) for study in studies
    }
    for exhibit in record.exhibits:
        reason = _outdated(exhibit, studies, results)
        if reason is not None:
            problems.append(f"{exhibit.name} is stale: {reason}")
    return problems


def check_manuscript(paper: Paper) -> list[str]:
    """Return the numbers with units typed into a paper's text (PAPER-8)."""
    texts = {
        path.relative_to(paper.folder).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(paper.folder.rglob("*.tex"))
        if path.relative_to(paper.folder).parts[0] not in {EXHIBITS, BUILD}
    }
    allowed = [number.text for number in paper.config.allowed_numbers]
    problems = [
        f"{name}:{typed.line}: {typed.text!r} may be a copied result: show results"
        f" with their macros, or allow the number in {PAPER_FILE}"
        for name, text in texts.items()
        for typed in typed_numbers(text, allowed)
    ]
    problems += [
        f"{PAPER_FILE} allows {entry!r}, which the manuscript doesn't have"
        for entry in allowed
        if not any(is_typed(text, entry) for text in texts.values())
    ]
    return problems


def _edited(paper: Paper, record: ExhibitsProvenance) -> list[str]:
    """Return which files aren't as their build left them."""
    folder = paper.folder / EXHIBITS
    there = {p.name for p in folder.iterdir() if not p.name.startswith(".")}
    problems = []
    for name, checksum in record.files.items():
        if name not in there:
            problems.append(f"{EXHIBITS}/{name} is missing")
        elif hashlib.sha256((folder / name).read_bytes()).hexdigest() != checksum:
            problems.append(f"{EXHIBITS}/{name} was edited after it was built")
    problems += [
        f"{EXHIBITS}/{name} isn't an exhibit that a build wrote"
        for name in sorted(there - set(record.files) - {PROVENANCE_FILE})
    ]
    return problems


def _code_changed(
    paper: Paper,
    record: ExhibitsProvenance,
    kinds: Sequence[KindOfTest],
    repo: Path,
    package: Path,
) -> list[str]:
    """Return whether the code that builds exhibits changed, and which files did."""
    script = paper.folder / SCRIPT
    journal = paper.config.journal
    if exhibits_fingerprint(script, journal, kinds, package) == record.fingerprint:
        return []
    files = [script, *(package / name for name in exhibits_files(journal, package))]
    files += [path for kind in kinds for path in shown_files(kind)]
    try:
        changed = changed_since(repo, record.commit, files)
    except ProvenanceError:
        changed = []  # such as a clone without that commit
    named = f": {', '.join(changed)}" if changed else ""
    since = f"changed since {record.commit[:SHORT_COMMIT]}{named}"
    return [f"its exhibits are stale: the code that builds them {since}"]


def _outdated(
    exhibit: Exhibit, studies: Sequence[CurrentStudy], results: dict[str, str]
) -> str | None:
    """Return why an exhibit's runs or results aren't the current ones, if so."""
    # A figure shows whole variations, so its runs must be exactly those of
    # some variations as they are now. One more replicate makes it stale too.
    shown = set(exhibit.read.runs)
    current: set[str] = set()
    for study in studies:
        for _, runs in study.variations:
            ids = {run_id for _, run_id in runs}
            if ids <= shown:
                current |= ids
    if shown != current:
        return (
            "its runs aren't the ones its study has now, so the study, its"
            " catalog entries or the simulation code changed"
        )
    for results_id, found in exhibit.read.results.items():
        if found.study not in results:
            return f"the paper no longer cites the study {found.study!r}"
        if results[found.study] != results_id:
            return (
                f"{found.study}'s results aren't the ones it was built from, so"
                " the study's runs or the analysis code changed"
            )
    return None


def _results_id(study: CurrentStudy, environment: str, package: Path) -> str:
    """Return the ID of a study's results once all its runs are done.

    `forge_yade.analysis` computes results under this ID (decision 0013). The
    tests build exhibits with it and check them here, so the two can't drift.
    """
    return identity_id(
        ResultsIdentity(
            study=study.name,
            loading=study.kind.name,
            variations=[
                ResultsVariation(
                    name=name,
                    runs=[ResultsRun(replicate=k, run_id=run) for k, run in runs],
                )
                for name, runs in study.variations
            ],
            analysis=analysis_fingerprint(study.kind, package),
            environment=environment,
        )
    )
