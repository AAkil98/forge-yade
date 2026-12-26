# SPDX-License-Identifier: MIT
"""Unit tests of exhibits, src/forge_yade/exhibits/, and of the results reader.

They build a made-up paper in a temporary git repo, from the results of the
example study rate-check. Its 2 variations of 3 replicates are complete runs
with made-up curves (see tests/unit/stores.py), in a temporary data store.
"""

from __future__ import annotations

import hashlib
import json
import re
import statistics
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import matplotlib as mpl
import pytest
from matplotlib import style

from forge_yade.analysis.results import build_results
from forge_yade.cli import planned_study
from forge_yade.config.study import load_study
from forge_yade.exhibits.build import STYLES, Paper, build_exhibits
from forge_yade.exhibits.builders import DAGGER, NOTE, Cited, ExhibitError, Exhibits
from forge_yade.orchestration.plan import make_plan
from forge_yade.provenance.fingerprint import exhibits_fingerprint
from forge_yade.schemas.paper import PROVENANCE_FILE, PaperConfig, read
from forge_yade.schemas.results import STATISTICS_FILE
from forge_yade.store.directories import DirectoryError
from forge_yade.store.layout import init_store
from forge_yade.store.readers import ResultsReader
from tests.unit.kinds import COMPRESSION
from tests.unit.repos import commit_all, git, make_repo
from tests.unit.stores import complete_run, series

if TYPE_CHECKING:
    from collections.abc import Callable

    from forge_yade.schemas.paper import ExhibitsProvenance

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
ENVIRONMENT = "sha256:" + "2" * 64
STUDY = "rate-check"
FIRST = "protocol.strain_rate=-0.05"
SECOND = "protocol.max_steps=20000000, protocol.strain_rate=-0.005"
JOURNAL = STYLES / "elsevier.mplstyle"
PEAKS = [4.00e6, 4.10e6, 4.26e6, 5.00e6, 5.10e6, 5.20e6]
FIGURE_ONLY = f"""
FAST = "{FIRST}"
SLOW = "{SECOND}"


def build(exhibits):
    exhibits.curves("stress-strain", "{STUDY}", {{FAST: "fast", SLOW: "slow"}})
"""
SCRIPT = f"""{FIGURE_ONLY}
    exhibits.value("peakStress", "{STUDY}", FAST, "peak_stress", "MPa")
"""


@dataclass
class Made:
    """A made-up paper, and the store its results are in."""

    store: Path
    repo: Path
    results_id: str
    runs: list[str]

    @property
    def folder(self) -> Path:
        """The paper's folder."""
        return self.repo / "papers" / "demo"

    def cited(self) -> dict[str, Cited]:
        """Return the study that the paper cites, with its results."""
        return {STUDY: Cited(self.results_id, COMPRESSION)}

    def exhibits(self) -> Exhibits:
        """Return exhibits to build one by one, without writing them."""
        return Exhibits(self.store, self.cited(), JOURNAL)

    def write(self, script: str) -> None:
        """Commit another `exhibits.py`."""
        (self.folder / "exhibits.py").write_text(script, encoding="utf-8")
        commit_all(self.repo)

    def build(self) -> ExhibitsProvenance:
        """Build the paper's exhibits."""
        text = (self.folder / "paper.toml").read_text(encoding="utf-8")
        config = PaperConfig.model_validate(tomllib.loads(text))
        paper = Paper("demo", self.folder, config)
        return build_exhibits(paper, self.store, self.cited(), ENVIRONMENT, self.repo)

    def built(self) -> dict[str, bytes]:
        """Return the files in the paper's `exhibits/`, by name."""
        return {p.name: p.read_bytes() for p in (self.folder / "exhibits").iterdir()}

    def compute(self) -> None:
        """Compute the study's results from the runs that are complete."""
        study = load_study(EXAMPLES, STUDY)
        planned = planned_study(study, make_plan(study, self.store, ENVIRONMENT))
        built = build_results(self.store, planned, ENVIRONMENT, self.repo)
        self.results_id = built.results_id


def make(tmp_path: Path, peaks: list[float]) -> Made:
    """Make the paper, with a complete run for each of the first `peaks`."""
    store = tmp_path / "store"
    store.mkdir()
    init_store(store, "the test's store")
    plan = make_plan(load_study(EXAMPLES, STUDY), store, ENVIRONMENT)
    runs = plan.runs[: len(peaks)]
    for run, peak in zip(runs, peaks, strict=True):
        complete_run(store, run.inputs, series(peak, 2.0e9))
    made = Made(
        store, make_repo(tmp_path / "repo"), "", [r.inputs.run_id for r in runs]
    )
    made.compute()
    made.folder.mkdir(parents=True)
    (made.folder / "paper.toml").write_text(
        f'journal = "elsevier"\nstudies = ["{STUDY}"]\n', encoding="utf-8"
    )
    made.write(SCRIPT)
    return made


@pytest.fixture
def made(tmp_path: Path) -> Made:
    """Return the paper, with every run of its study complete."""
    return make(tmp_path, PEAKS)


def change(path: Path, edit: Callable[[dict[str, Any]], object]) -> None:
    """Change a JSON file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    edit(data)
    path.write_text(json.dumps(data), encoding="utf-8")


# What is written: PAPER-2, PAPER-6 and REPRO-8.


@pytest.mark.req("REPRO-8", "PAPER-1", "PAPER-6", "ARCH-10")
def test_a_build_writes_each_exhibit_and_what_it_was_built_from(made: Made) -> None:
    """By ID and checksum, with the code and the image that built it."""
    record = made.build()
    files = made.built()
    assert set(files) == {
        "stress-strain.pdf",
        "stress-strain.png",
        "values.tex",
        PROVENANCE_FILE,
    }
    assert read(made.folder / "exhibits" / PROVENANCE_FILE) == record
    assert record.files == {
        name: hashlib.sha256(data).hexdigest()
        for name, data in files.items()
        if name != PROVENANCE_FILE
    }
    assert record.paper == "demo"
    assert record.commit == git(made.repo, "rev-parse", "HEAD").strip()
    assert record.environment == ENVIRONMENT
    assert record.fingerprint == exhibits_fingerprint(
        made.folder / "exhibits.py", "elsevier", [COMPRESSION]
    )
    figure, value = record.exhibits
    assert figure.read.results == {}
    assert figure.read.runs == {
        run: {"series.csv": hashlib.sha256(series(peak, 2.0e9)).hexdigest()}
        for run, peak in zip(made.runs, PEAKS, strict=True)
    }
    table = made.store / "results" / STUDY / made.results_id / STATISTICS_FILE
    assert value.read.runs == {}
    assert value.read.results[made.results_id].study == STUDY
    assert value.read.results[made.results_id].files == {
        STATISTICS_FILE: hashlib.sha256(table.read_bytes()).hexdigest()
    }


@pytest.mark.req("PAPER-2", "PAPER-3")
def test_a_figure_is_a_vector_pdf_with_its_fonts_and_a_png(made: Made) -> None:
    """One column wide, with TrueType fonts embedded and no bitmap inside."""
    made.build()
    files = made.built()
    pdf = files["stress-strain.pdf"]
    assert pdf.startswith(b"%PDF-")
    fonts = re.findall(rb"/BaseFont /(\S+)", pdf)
    assert fonts
    assert all(b"STIX" in font for font in fonts)
    descriptors = pdf.count(b"/Type /FontDescriptor")
    assert pdf.count(b"/FontFile2") == descriptors > 0
    assert b"/Type3" not in pdf
    assert b"/Subtype /Image" not in pdf
    box = re.search(rb"/MediaBox \[ 0 0 (\S+) (\S+) \]", pdf)
    assert box is not None
    assert float(box[1]) / 72 * 25.4 == pytest.approx(90, abs=0.1)
    assert files["stress-strain.png"].startswith(b"\x89PNG\r\n")


@pytest.mark.req("PAPER-2")
def test_a_value_has_its_unit_precision_and_scatter(made: Made) -> None:
    """The mean ± the sample standard deviation, and how many replicates."""
    made.build()
    lines = made.built()["values.tex"].decode().splitlines()
    assert lines[0].startswith("% ")
    options = "uncertainty-mode=separate, separate-uncertainty-units=single"
    assert statistics.stdev(PEAKS[:3]) == pytest.approx(0.131e6, rel=0.01)
    assert lines[1:] == [
        (
            rf"\newcommand{{\peakStress}}{{\qty[{options}]{{4.12 \pm 0.13}}"
            rf"{{\mega\pascal}} ($n = 3$){DAGGER}}}"
        )
    ]


@pytest.mark.req("PAPER-2")
@pytest.mark.parametrize(
    ("peaks", "written"),
    [
        # Rounding 0.0996 up to 0.10 keeps two digits.
        ([4.0004e6, 4.1e6, 4.1996e6], r"4.10 \pm 0.10"),
        ([4.10e6, 4.11e6, 4.12e6], r"4.110 \pm 0.010"),
        ([20e6, 40e6, 60e6], r"40 \pm 20"),
        ([100e6, 300e6, 500e6], r"300 \pm 200"),
    ],
)
def test_the_scatter_sets_the_precision(
    tmp_path: Path, peaks: list[float], written: str
) -> None:
    """Two of its digits are written, and the mean has as many decimals."""
    exhibits = make(tmp_path, peaks).exhibits()
    exhibits.value("peakStress", STUDY, FIRST, "peak_stress", "MPa")
    assert f"{{{written}}}" in exhibits.macros[0]


@pytest.mark.req("REPRO-8", "PAPER-6")
def test_building_again_writes_the_same_bytes(made: Made) -> None:
    """So git shows a change only when an exhibit changed."""
    made.build()
    before = made.built()
    made.build()
    assert made.built() == before


@pytest.mark.req("PAPER-6")
def test_an_exhibit_no_longer_built_is_removed(made: Made) -> None:
    """And a hidden file that a file browser wrote is left alone."""
    made.build()
    hidden = made.folder / "exhibits" / ".DS_Store"
    hidden.write_text("a file browser's")
    left = made.folder / "exhibits" / ".values.tex.tmp-abc"
    left.write_text("an interrupted build's")
    made.write(FIGURE_ONLY)
    made.build()
    assert set(made.built()) == {
        ".DS_Store",
        "stress-strain.pdf",
        "stress-strain.png",
        PROVENANCE_FILE,
    }


@pytest.mark.req("PAPER-6")
def test_a_file_that_no_build_wrote_stops_the_build(made: Made) -> None:
    """Rather than being deleted, and nothing is written."""
    made.build()
    before = made.built()
    mine = made.folder / "exhibits" / "sketch.pdf"
    mine.write_text("drawn by hand")
    made.write(FIGURE_ONLY)
    with pytest.raises(ExhibitError, match=r"files no build wrote: sketch\.pdf"):
        made.build()
    assert made.built() == {**before, "sketch.pdf": b"drawn by hand"}


# The journal's style: PAPER-3.


@pytest.mark.req("PAPER-3")
def test_the_figure_follows_the_journals_style(made: Made, tmp_path: Path) -> None:
    """Another style changes its size and colors, with the same exhibit code."""
    other = tmp_path / "other.mplstyle"
    other.write_text(
        "figure.figsize: 5, 3\nfont.family: DejaVu Sans\npdf.fonttype: 42\n"
        "axes.prop_cycle: cycler('color', ['ff0000', '0000ff'])\n"
        "pdf.compression: 0\n"
    )
    exhibits = Exhibits(made.store, made.cited(), other)
    exhibits.curves("stress-strain", STUDY, {FIRST: "fast", SECOND: "slow"})
    pdf = exhibits.files["stress-strain.pdf"]
    assert b"/MediaBox [ 0 0 360 216 ]" in pdf
    assert b"DejaVuSans" in pdf
    assert b"STIX" not in pdf
    # Each variation's color is set as often: once per replicate, and the legend's.
    assert pdf.count(b"1 0 0 RG") == pdf.count(b"0 0 1 RG") > 0


@pytest.mark.req("PAPER-3")
def test_a_users_matplotlib_settings_change_nothing(made: Made) -> None:
    """Only the journal's style file counts."""
    first, second = made.exhibits(), made.exhibits()
    first.curves("stress-strain", STUDY, {FIRST: "fast"})
    with mpl.rc_context({"font.size": 20, "lines.linewidth": 9, "axes.grid": True}):
        second.curves("stress-strain", STUDY, {FIRST: "fast"})
    assert first.files == second.files


@pytest.mark.req("PAPER-3")
def test_elseviers_style_keeps_its_artwork_rules() -> None:
    """One column of 90 mm, text of 7 pt, lines within 0.1 and 1.5 pt."""
    with style.context(JOURNAL, after_reset=True):
        width, _ = mpl.rcParams["figure.figsize"]
        assert width * 25.4 == pytest.approx(90, abs=0.1)
        for size in (
            *("font.size", "axes.labelsize", "xtick.labelsize", "ytick.labelsize"),
            *("legend.fontsize", "figure.labelsize"),
        ):
            assert mpl.rcParams[size] == 7  # noqa: PLR2004 - Elsevier's, in pt
        for line in ("lines.linewidth", "axes.linewidth", "xtick.major.width"):
            assert 0.1 <= mpl.rcParams[line] <= 1.5  # noqa: PLR2004 - Elsevier's


@pytest.mark.req("PAPER-3")
def test_more_variations_than_colors_are_refused(made: Made, tmp_path: Path) -> None:
    """Rather than giving two of them the same color."""
    one = tmp_path / "one.mplstyle"
    one.write_text("axes.prop_cycle: cycler('color', ['ff0000'])\n")
    exhibits = Exhibits(made.store, made.cited(), one)
    with pytest.raises(ExhibitError, match=r"2 variations to draw.* has 1 colors"):
        exhibits.curves("stress-strain", STUDY, {FIRST: "fast", SECOND: "slow"})
    assert exhibits.files == {}


@pytest.mark.req("PAPER-2", "PAPER-3")
def test_a_character_the_font_lacks_is_refused(made: Made) -> None:
    """Rather than left out: s⁻¹ would be printed as s ¹."""
    exhibits = made.exhibits()
    names = {FIRST: "0.05 s⁻¹", SECOND: "0.005 s⁻¹"}
    with pytest.raises(ExhibitError, match=r"stress-strain: Glyph .* missing"):
        exhibits.curves("stress-strain", STUDY, names)
    assert exhibits.files == {}
    exhibits.curves("stress-strain", STUDY, {FIRST: "fast", SECOND: r"0.005 s$^{-1}$"})


@pytest.mark.req("PAPER-3")
def test_a_journal_without_a_style_is_refused(made: Made) -> None:
    """The error lists the journals that have one."""
    config = made.folder / "paper.toml"
    config.write_text(config.read_text().replace("elsevier", "nature"))
    commit_all(made.repo)
    with pytest.raises(ExhibitError, match="'nature', only for elsevier"):
        made.build()


# The safeguards: REPRO-9 and PAPER-7.


BUILD: dict[str, Callable[[Exhibits], None]] = {
    "figure": lambda e: e.curves("stress-strain", STUDY, {FIRST: "fast"}),
    "value": lambda e: e.value("peakStress", STUDY, FIRST, "peak_stress", "MPa"),
}
"""An exhibit of each kind, from the study's first variation."""


@pytest.mark.req("REPRO-9")
@pytest.mark.parametrize("kind", ["figure", "value"])
def test_a_run_of_uncommitted_code_feeds_no_exhibit(made: Made, kind: str) -> None:
    """Neither a figure of its curve, nor a value computed from it."""
    record = made.store / "runs" / made.runs[1] / "provenance.json"
    change(record, lambda d: d["code"].update(uncommitted=True))
    exhibits = made.exhibits()
    with pytest.raises(ExhibitError, match=f"run {made.runs[1]} ran with uncommitted"):
        BUILD[kind](exhibits)
    assert exhibits.built == []


@pytest.mark.req("REPRO-9")
def test_results_of_uncommitted_code_feed_no_exhibit(made: Made) -> None:
    """Even from runs of committed code."""
    folder = made.store / "results" / STUDY / made.results_id
    change(folder / "provenance.json", lambda d: d["code"].update(uncommitted=True))
    with pytest.raises(ExhibitError, match="computed with uncommitted changes"):
        made.build()


@pytest.mark.req("REPRO-9")
def test_uncommitted_code_builds_no_exhibit(made: Made) -> None:
    """Such as a paper's `exhibits.py` that isn't committed yet."""
    (made.folder / "exhibits.py").write_text(FIGURE_ONLY, encoding="utf-8")
    with pytest.raises(ExhibitError, match="only from committed code"):
        made.build()
    assert not (made.folder / "exhibits").exists()


@pytest.mark.req("PAPER-7")
def test_exhibits_of_an_uncalibrated_material_say_so(
    made: Made, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A figure in a note, a value with a dagger; an accepted material's don't."""
    notes: list[str] = []
    monkeypatch.setattr(
        "matplotlib.figure.Figure.supxlabel", lambda _, text: notes.append(text)
    )
    marked = made.exhibits()
    marked.curves("stress-strain", STUDY, {FIRST: "fast"})
    marked.value("peakStress", STUDY, FIRST, "peak_stress", "MPa")
    assert notes == [NOTE]
    assert DAGGER in marked.macros[0]
    # No origin is an accepted material's before calibration exists (CAL-4).
    monkeypatch.setattr("forge_yade.exhibits.builders.NOT_ACCEPTED", frozenset())
    accepted = made.exhibits()
    accepted.curves("stress-strain", STUDY, {FIRST: "fast"})
    accepted.value("peakStress", STUDY, FIRST, "peak_stress", "MPa")
    assert notes == [NOTE]
    assert DAGGER not in accepted.macros[0]


# What can't be built: the error names the exhibit.


@pytest.mark.req("PAPER-1", "PAPER-2")
@pytest.mark.parametrize(
    ("call", "message"),
    [
        (
            lambda e: e.curves("s", "other", {FIRST: "fast"}),
            r"s: paper\.toml doesn't list the study 'other'",
        ),
        (
            lambda e: e.curves("s", STUDY, {"base": "base"}),
            "s: rate-check has no variation 'base', only 'protocol",
        ),
        (lambda e: e.curves("s", STUDY, {}), "s: 0 variations to draw"),
        (
            lambda e: e.curves("Stress Strain", STUDY, {FIRST: "fast"}),
            "Stress Strain: .*not a figure's name",
        ),
        (
            lambda e: e.value("peak1", STUDY, FIRST, "peak_stress", "MPa"),
            "peak1: .*not a value's name",
        ),
        (
            lambda e: e.value("peak", STUDY, FIRST, "peak_stress", "%"),
            r"peak: no metric 'peak_stress' to write in %, only peak_stress \(Pa\)",
        ),
        (
            lambda e: e.value("peak", STUDY, FIRST, "toughness", "MPa"),
            "peak: no metric 'toughness'",
        ),
        (
            lambda e: [
                e.value("peak", STUDY, FIRST, "peak_stress", unit)
                for unit in ("MPa", "GPa")
            ],
            "peak: the paper has two exhibits with this name",
        ),
    ],
)
def test_an_exhibit_that_cant_be_built_says_why(
    made: Made, call: Callable[[Exhibits], object], message: str
) -> None:
    """In one line that names it."""
    with pytest.raises(ExhibitError, match=message):
        call(made.exhibits())


@pytest.mark.req("PAPER-2")
@pytest.mark.parametrize(
    ("peaks", "variation", "message"),
    [
        ([4.0e6], FIRST, "has 1 complete run"),
        ([4.0e6, 4.1e6], SECOND, "has no complete runs"),
        ([4.0e6, 4.0e6], FIRST, "runs all have the same peak_stress"),
    ],
)
def test_a_value_without_scatter_is_refused(
    tmp_path: Path, peaks: list[float], variation: str, message: str
) -> None:
    """Rather than printed as if it were certain."""
    exhibits = make(tmp_path, peaks).exhibits()
    with pytest.raises(ExhibitError, match=message):
        exhibits.value("peakStress", STUDY, variation, "peak_stress", "MPa")


@pytest.mark.req("PAPER-1")
@pytest.mark.parametrize(
    ("script", "message"),
    [
        ("", r"demo/exhibits\.py defines no build\(exhibits\)"),
        ("def build(exhibits): pass\n", r"demo/exhibits\.py builds no exhibit"),
    ],
)
def test_a_script_that_builds_nothing_is_refused(
    made: Made, script: str, message: str
) -> None:
    """Rather than emptying the paper's exhibits."""
    made.write(script)
    with pytest.raises(ExhibitError, match=message):
        made.build()


@pytest.mark.req("PAPER-1")
def test_a_paper_without_a_script_is_refused(made: Made) -> None:
    """The error says what the script is for."""
    git(made.repo, "rm", "-q", "papers/demo/exhibits.py")
    commit_all(made.repo)
    with pytest.raises(ExhibitError, match="which exhibits to build"):
        made.build()


# The results reader: PAPER-1 and DATA-3.


@pytest.mark.req("PAPER-1", "REPRO-8")
def test_the_results_reader_records_each_table_it_read(made: Made) -> None:
    """And not the record it checks them against."""
    reader = ResultsReader(made.store)
    assert reader.record(STUDY, made.results_id).results_id == made.results_id
    assert reader.read == {}
    data = reader.output(STUDY, made.results_id, STATISTICS_FILE)
    [(results_id, found)] = reader.read.items()
    assert (results_id, found.study) == (made.results_id, STUDY)
    assert found.files == {STATISTICS_FILE: hashlib.sha256(data).hexdigest()}


@pytest.mark.req("PAPER-1", "DATA-3")
@pytest.mark.parametrize(
    ("which", "message"),
    [
        ("changed", "doesn't match its checksum"),
        ("missing", "is missing, and the results' record lists it"),
        ("unlisted", "results have no such table"),
        ("absent", "the results aren't there"),
        ("moved", "is that of rate-check/"),
        ("unreadable", "results/9"),
    ],
)
def test_the_results_reader_reads_only_whole_results(
    made: Made, which: str, message: str
) -> None:
    """Unchanged since they were computed, in their own folder."""
    folder = made.store / "results" / STUDY / made.results_id
    results_id, name = made.results_id, STATISTICS_FILE
    match which:
        case "changed":
            (folder / name).write_text("variation,runs\n")
        case "missing":
            (folder / name).unlink()
        case "unlisted":
            name = "notes.txt"
        case "absent":
            results_id = "0" * 64
        case "moved":
            results_id = "0" * 64
            folder.rename(folder.with_name(results_id))
        case _:
            change(folder / "provenance.json", lambda d: d.update(format="results/9"))
    reader = ResultsReader(made.store)
    with pytest.raises(DirectoryError, match=message):
        reader.output(STUDY, results_id, name)
    assert reader.read == {}
