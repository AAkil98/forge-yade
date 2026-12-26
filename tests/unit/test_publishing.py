# SPDX-License-Identifier: MIT
"""Unit tests of checking papers, src/forge_yade/publishing/ (PAPER-8).

A made-up paper is built in a temporary repo from the example rate check,
whose runs are complete with made-up curves. A test then changes something,
and `forge paper check` has to find it. The repo holds a copy of the package,
which a test can change to play a change of forge's own code.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path

import pytest

from forge_yade import cli
from forge_yade.config.paper import load_paper
from forge_yade.config.plugins import TESTS
from forge_yade.config.study import load_study
from forge_yade.exhibits.build import Paper
from forge_yade.orchestration.plan import make_plan
from forge_yade.provenance.fingerprint import PACKAGE
from forge_yade.publishing.check import built_exhibits, check_exhibits
from forge_yade.publishing.numbers import typed_numbers
from forge_yade.store.layout import init_store
from tests.unit.kinds import KIND, copy_compression
from tests.unit.repos import commit_all, git
from tests.unit.stores import complete_run, series

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ENVIRONMENT = "sha256:" + "2" * 64
SCRIPT = """
STUDY = "rate-check"
FAST = "protocol.strain_rate=-0.05"


def build(exhibits):
    exhibits.curves("stress-strain", STUDY, {FAST: "fast"})
    exhibits.value("peakStress", STUDY, FAST, "peak_stress", "MPa")
"""
MANUSCRIPT = r"""\documentclass{article}
\input{exhibits/values.tex}
\begin{document}
A cube of 100~mm reaches \peakStress{}.
\includegraphics[width=80mm]{exhibits/stress-strain.pdf}
\end{document}
"""
PLUGIN = f"{TESTS}/{KIND}"
STALE_RUNS = "its runs aren't the ones its study has now"
STALE_RESULTS = "rate-check's results aren't the ones it was built from"


@dataclass
class Made:
    """A paper with its built exhibits, in a made-up repo."""

    repo: Path

    @property
    def folder(self) -> Path:
        """The paper's folder."""
        return self.repo / "papers" / "demo"

    @property
    def package(self) -> Path:
        """The repo's copy of the package."""
        return self.repo / "src" / "forge_yade"

    def problems(self) -> list[str]:
        """Return the exhibits' problems, with the repo's copy of the code."""
        paper = Paper("demo", self.folder, load_paper(self.repo, "demo"))
        record = built_exhibits(paper)
        assert record is not None
        studies = [
            cli.current_study(name, record.environment, self.package)
            for name in paper.config.studies
        ]
        return check_exhibits(paper, record, studies, self.repo, self.package)


def edit(path: Path, old: str, new: str) -> None:
    """Replace text that a file has once."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path.name, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.fixture
def made(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Made:
    """Return the paper, built and unchanged since; no data store is set."""
    repo = tmp_path / "repo"
    for name in ("catalog", "studies", "papers"):
        shutil.copytree(EXAMPLES / name, repo / name)
    copy_compression(repo)
    shutil.copytree(
        PACKAGE,
        repo / "src" / "forge_yade",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    folder = repo / "papers" / "demo"
    (folder / "exhibits.py").write_text(SCRIPT)
    (folder / "manuscript.tex").write_text(MANUSCRIPT)
    edit(folder / "paper.toml", "example-journal", "elsevier")
    git(repo, "init", "-q")
    commit_all(repo)
    store = tmp_path / "store"
    store.mkdir()
    init_store(store, "the test's store")
    for index, run in enumerate(
        make_plan(load_study(repo, "rate-check"), store, ENVIRONMENT).runs
    ):
        complete_run(store, run.inputs, series(4e6 + 1e5 * index, 2e9))
    markers = tmp_path / "markers"
    markers.mkdir()
    (markers / "environment").touch()
    monkeypatch.setattr(cli, "REPO", repo)
    monkeypatch.setattr(cli, "MARKERS", markers)
    monkeypatch.setenv("FORGE_ENVIRONMENT_ID", ENVIRONMENT)
    with monkeypatch.context() as building:
        building.setenv("FORGE_DATA_STORE", str(store))
        assert cli.main(["paper", "build", "demo"]) == 0
    monkeypatch.delenv("FORGE_DATA_STORE", raising=False)
    return Made(repo)


# The command: PAPER-8 and decision 0020.


@pytest.mark.req("PAPER-8")
def test_a_paper_just_built_passes(
    made: Made, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Without a data store, and in another environment than its exhibits'."""
    capsys.readouterr()
    assert made.problems() == []
    monkeypatch.setenv("FORGE_ENVIRONMENT_ID", "sha256:" + "3" * 64)
    assert cli.main(["paper", "check", "demo"]) == 0
    found = capsys.readouterr()
    assert found.err == ""
    assert found.out.splitlines() == [
        "forge: demo: exhibits current, and no number with a unit typed"
    ]


@pytest.mark.req("PAPER-8")
def test_every_problem_is_listed(
    made: Made, capsys: pytest.CaptureFixture[str]
) -> None:
    """The exhibits' with the command that fixes them, then the manuscript's."""
    (made.folder / "exhibits" / "values.tex").write_text("% 9.99\n")
    edit(made.folder / "manuscript.tex", "reaches", "reaches 7.1 MPa, or")
    assert cli.main(["paper", "check", "demo"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "forge: demo: exhibits/values.tex was edited after it was built",
        "forge: demo: forge paper build demo rebuilds its exhibits",
        (
            "forge: demo: manuscript.tex:4: '7.1 MPa' may be a copied result: show"
            " results with their macros, or allow the number in paper.toml"
        ),
    ]


@pytest.mark.req("PAPER-8")
def test_a_paper_without_exhibits_fails(
    made: Made, capsys: pytest.CaptureFixture[str]
) -> None:
    """The error says what builds them."""
    shutil.rmtree(made.folder / "exhibits")
    assert cli.main(["paper", "check", "demo"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "forge: demo: it has no built exhibits",
        "forge: demo: forge paper build demo rebuilds its exhibits",
    ]


@pytest.mark.req("PAPER-8", "ARCH-11")
def test_a_record_that_cant_be_read_fails(
    made: Made, capsys: pytest.CaptureFixture[str]
) -> None:
    """Such as one of a format version this forge doesn't know."""
    edit(made.folder / "exhibits" / "provenance.json", "exhibits/1", "exhibits/9")
    assert cli.main(["paper", "check", "demo"]) == 1
    assert "exhibits/9" in capsys.readouterr().err


# Stale exhibits: what they were built from changed.


@pytest.mark.req("PAPER-8", "EXP-7")
@pytest.mark.parametrize(
    ("file", "old", "new"),
    [
        ("studies/rate-check/study.toml", "replicates = 3", "replicates = 4"),
        ("studies/rate-check/study.toml", "replicates = 3", "replicates = 2"),
        ("src/forge_yade/sim/run.py", "from __future__", "# changed\nfrom __future__"),
        (f"{PLUGIN}/loading.py", "from __future__", "# changed\nfrom __future__"),
    ],
    ids=["one more replicate", "one fewer", "simulation code", "the test's loading"],
)
def test_other_runs_make_every_exhibit_stale(
    made: Made, file: str, old: str, new: str
) -> None:
    """A figure of the runs, and a value from their results."""
    edit(made.repo / file, old, new)
    figure, value = made.problems()
    assert figure.startswith(f"stress-strain is stale: {STALE_RUNS}")
    assert value.startswith(f"peakStress is stale: {STALE_RESULTS}")


@pytest.mark.req("PAPER-8")
def test_a_variation_that_a_figure_doesnt_show_leaves_it_current(made: Made) -> None:
    """The study's results do change, and with them the value's source."""
    edit(made.repo / "studies/rate-check/study.toml", "-0.005", "-0.004")
    [value] = made.problems()
    assert value.startswith(f"peakStress is stale: {STALE_RESULTS}")


@pytest.mark.req("PAPER-8")
def test_a_study_no_longer_cited_makes_its_exhibits_stale(made: Made) -> None:
    """Even if its runs are unchanged."""
    edit(made.folder / "paper.toml", '["rate-check"]', '["density-sweep"]')
    figure, value = made.problems()
    assert figure.startswith("stress-strain is stale")
    assert "no longer cites the study 'rate-check'" in value


# Stale exhibits: the code that builds them changed.


@pytest.mark.req("PAPER-8", "REPRO-8")
@pytest.mark.parametrize(
    ("file", "also"),
    [
        ("papers/demo/exhibits.py", []),
        ("src/forge_yade/exhibits/builders.py", []),
        ("src/forge_yade/exhibits/styles/elsevier.mplstyle", []),
        ("src/forge_yade/analysis/results.py", [STALE_RESULTS]),
        (f"{PLUGIN}/results.py", [STALE_RESULTS]),
        (f"{PLUGIN}/test.toml", []),
    ],
)
def test_changed_exhibit_code_makes_exhibits_stale(
    made: Made, file: str, also: list[str]
) -> None:
    """The message names the commit they were built at, and the file."""
    commit = git(made.repo, "rev-parse", "HEAD").strip()
    with (made.repo / file).open("a", encoding="utf-8") as code:
        code.write("# changed\n")
    first, *others = made.problems()
    assert first == (
        "its exhibits are stale: the code that builds them changed since"
        f" {commit[:7]}: {file}"
    )
    assert len(others) == len(also)
    assert all(reason in other for reason, other in zip(also, others, strict=True))


@pytest.mark.req("PAPER-8")
def test_a_clone_without_the_commit_still_finds_them_stale(made: Made) -> None:
    """Such as a shallow one: only the files' names are left out."""
    record = made.folder / "exhibits" / "provenance.json"
    data = json.loads(record.read_text(encoding="utf-8"))
    record.write_text(json.dumps({**data, "commit": "0" * 40}), encoding="utf-8")
    (made.folder / "exhibits.py").write_text(SCRIPT + "# changed\n")
    assert made.problems() == [
        "its exhibits are stale: the code that builds them changed since 0000000"
    ]


# Exhibits edited by hand.


@pytest.mark.req("PAPER-8")
def test_an_edited_missing_or_added_file_is_found(made: Made) -> None:
    """A hidden file, which file browsers write, isn't."""
    folder = made.folder / "exhibits"
    edit(folder / "values.tex", r"\pm", r"\pm 0.0 +")
    (folder / "stress-strain.png").unlink()
    (folder / "sketch.pdf").write_text("drawn by hand")
    (folder / ".DS_Store").write_text("a file browser's")
    assert sorted(made.problems()) == [
        "exhibits/sketch.pdf isn't an exhibit that a build wrote",
        "exhibits/stress-strain.png is missing",
        "exhibits/values.tex was edited after it was built",
    ]


@pytest.mark.req("PAPER-8")
def test_exhibits_copied_from_another_paper_are_found(made: Made) -> None:
    """Later papers start from the demo paper's folder (§12.1)."""
    made.folder.rename(made.folder.with_name("next"))
    paper = Paper("next", made.folder.with_name("next"), load_paper(made.repo, "next"))
    record = built_exhibits(paper)
    assert record is not None
    studies = [cli.current_study("rate-check", record.environment)]
    assert check_exhibits(paper, record, studies, made.repo) == [
        "its exhibits were built for the paper 'demo'"
    ]


# Numbers with units typed into the manuscript.


@pytest.mark.req("PAPER-8")
@pytest.mark.parametrize(
    "text",
    [
        "7.15 MPa",
        "7.15~MPa",
        "7.15MPa",
        "7.15\nMPa",
        r"7.15\,MPa",
        r"$7.15\,\mathrm{MPa}$",
        r"$7.15$ MPa",
        r"$7.15$~\text{MPa}",
        r"7{,}15 MPa",
        r"7.15\,\unit{\mega\pascal}",
        r"\qty{7.15}{\mega\pascal}",
        r"\qty[uncertainty-mode=separate]{7.15 \pm 0.33}{\mega\pascal}",
        r"\SI{7.15}{MPa}",
        r"\qtyrange{6.7}{7.7}{\mega\pascal}",
        r"$2.0 \times 10^{9}$ Pa",
        "2.0e9 Pa",
        "50-mm",
        "50 millimetres",
        "10,000 N",
        "890 kg/m$^3$",
        "0.1/s",
        r"0.1 s$^{-1}$",
        r"4.7\%",
        r"4.7 \%",
        "4.7 per cent",
        "4.7 percent",
        "20 °C",
        r"$30^\circ$",
        r"$30^{\circ}$",
        r"\ang{30}",
        "10 minutes",
        "3 h",
        "2 µm",
    ],
)
def test_a_typed_number_with_a_unit_is_found(text: str) -> None:
    """However it's written, on the line where it starts."""
    [found] = typed_numbers(f"First line.\nIt reaches {text}, about.\n")
    assert found.line == 2  # noqa: PLR2004 - the text's second line
    assert any(digit in found.text for digit in "0123456789")


@pytest.mark.req("PAPER-8")
@pytest.mark.parametrize(
    "text",
    [
        r"\peakStress{}",
        "Figure 3 shows ten replicates.",
        "In 2010, version 2026.1.0 of YADE",
        "density class 500; they",
        "3 specimens, 5 materials and 12 months",
        "% 7.15 MPa, in a comment",
        r"about \\% 7.15 MPa, after a line break",
        r"\includegraphics[width=80mm]{exhibits/stress-strain.pdf}",
        r"\vspace{3mm} \hspace*{2 cm}",
        r"\setlength{\parindent}{5mm}",
        r"a \\[2mm] b",
        r"\begin{tabular}{p{20mm}l}",
        r"\begin{minipage}[t]{80mm}",
        r"\usepackage[margin=25mm]{geometry}",
        r"\rule{10mm}{0.2mm}",
        r"\ref{fig:5 mm} \label{50mm} \cite[p.~3]{h2010}",
        r"\url{https://example.org/10m/3s}",
        "12pt and 2em",
        r"$n = 10$",
        r"\num{7.15}",
        r"\qty{\width}{\milli\metre}",
        "sample A1 m",
    ],
)
def test_other_numbers_arent_reported(text: str) -> None:
    """No unit, not shown to readers, or not typed."""
    assert typed_numbers(f"First line.\n{text}\n") == []


@pytest.mark.req("PAPER-8")
def test_allowed_numbers_arent_reported_whatever_their_spaces() -> None:
    """The whole number only: allowing `0 mm` doesn't allow `50 mm`."""
    text = "a 100~mm cube, 100\nmm wide,\nthen 50 mm and 1100 mm"
    found = [typed.text for typed in typed_numbers(text, ["100 mm"])]
    assert found == ["50 mm", "1100 mm"]
    assert len(typed_numbers(text, ["0 mm"])) == 4  # noqa: PLR2004 - all of them


@pytest.mark.req("PAPER-8")
def test_every_source_of_the_manuscript_is_read(
    made: Made, capsys: pytest.CaptureFixture[str]
) -> None:
    """Not the exhibits, whose macros hold results, nor compiled files."""
    for name in ("sections/method.tex", "build/copy.tex"):
        path = made.folder / name
        path.parent.mkdir()
        path.write_text("Loaded\nat 0.1/s.\n")
    edit(made.folder / "manuscript.tex", "100~mm", "side")
    assert cli.main(["paper", "check", "demo"]) == 1
    typed, unused = capsys.readouterr().err.splitlines()
    assert typed.startswith("forge: demo: sections/method.tex:2: '0.1/s' may be")
    assert unused == (
        "forge: demo: paper.toml allows '100 mm', which the manuscript doesn't have"
    )
