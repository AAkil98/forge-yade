# SPDX-License-Identifier: MIT
"""Checks of this repo's own papers, in `papers/`, without simulations or LaTeX.

Each paper is copied into a temporary repo, and its exhibits are built from
its studies' real plans, whose runs are complete with made-up curves. So a
paper that names a study, a variation or an exhibit that isn't there fails
here, before anything runs.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from forge_yade import cli
from forge_yade.config.paper import load_paper
from forge_yade.config.study import load_study
from forge_yade.exhibits.build import Paper
from forge_yade.orchestration.plan import make_plan
from forge_yade.publishing.check import check_manuscript
from forge_yade.schemas.paper import PROVENANCE_FILE, VALUES_FILE, read
from forge_yade.store.layout import init_store
from tests.unit.repos import commit_all, git
from tests.unit.stores import complete_run, series

REPO = Path(__file__).resolve().parents[2]
PAPERS = sorted(path.parent.name for path in REPO.glob("papers/*/paper.toml"))
ENVIRONMENT = "sha256:" + "2" * 64


def test_there_is_a_paper_to_check() -> None:
    """The demo paper, which later papers start from (§12.1)."""
    assert "demo" in PAPERS


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return a committed copy of the papers, studies and catalog, in a new repo."""
    copied = tmp_path / "repo"
    for folder in ("catalog", "studies", "papers"):
        shutil.copytree(
            REPO / folder,
            copied / folder,
            ignore=shutil.ignore_patterns("exhibits", "build", "__pycache__"),
        )
    git(copied, "init", "-q")
    commit_all(copied)
    markers = tmp_path / "markers"
    markers.mkdir()
    (markers / "environment").touch()
    store = tmp_path / "store"
    store.mkdir()
    init_store(store, "the test's store")
    monkeypatch.setattr(cli, "REPO", copied)
    monkeypatch.setattr(cli, "MARKERS", markers)
    monkeypatch.setenv("FORGE_ENVIRONMENT_ID", ENVIRONMENT)
    monkeypatch.setenv("FORGE_DATA_STORE", str(store))
    return copied


@pytest.mark.req("PAPER-1", "PAPER-6")
@pytest.mark.parametrize("paper", PAPERS)
def test_a_paper_shows_exactly_the_exhibits_it_builds(
    repo: Path, tmp_path: Path, paper: str
) -> None:
    """Its manuscript includes every figure and value, and no file that isn't one."""
    store = tmp_path / "store"
    for study in load_paper(repo, paper).studies:
        plan = make_plan(load_study(repo, study), store, ENVIRONMENT)
        for index, run in enumerate(plan.runs):
            complete_run(store, run.inputs, series(4e6 + 1e5 * index, 2e9))
    assert cli.main(["paper", "build", paper]) == 0
    folder = repo / "papers" / paper
    built = read(folder / "exhibits" / PROVENANCE_FILE)
    text = (folder / "manuscript.tex").read_text(encoding="utf-8")
    shown = set(
        re.findall(r"\\(?:input|includegraphics)(?:\[.*?\])?{exhibits/(.*?)}", text)
    )
    values = [exhibit.name for exhibit in built.exhibits if exhibit.kind == "value"]
    figures = [e.name for e in built.exhibits if e.kind == "figure"]
    assert shown == {f"{name}.pdf" for name in figures} | (
        {VALUES_FILE} if values else set()
    )
    for name in values:
        assert re.search(rf"\\{name}(?![A-Za-z])", text), f"\\{name} isn't shown"


@pytest.mark.req("PAPER-8")
@pytest.mark.parametrize("paper", PAPERS)
def test_a_paper_types_no_number_that_may_be_a_result(paper: str) -> None:
    """But those its `paper.toml` allows, each still in the text."""
    folder = REPO / "papers" / paper
    assert check_manuscript(Paper(paper, folder, load_paper(REPO, paper))) == []
