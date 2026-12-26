# SPDX-License-Identifier: MIT
"""Unit tests of `forge compare` and of the plan's warning (REPRO-6).

The example rate check is completed twice, in two data stores, as if in two
environments. Its curves are made up, so each set's metrics are known.
"""

from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pytest

from forge_yade import cli
from forge_yade.analysis.comparison import margins
from forge_yade.analysis.results import ResultsError, results_metrics, run_metrics
from forge_yade.config.study import load_study
from forge_yade.orchestration.plan import make_plan
from forge_yade.store.layout import init_store
from tests.unit.kinds import COMPRESSION
from tests.unit.repos import commit_all, git
from tests.unit.stores import complete_run, series

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
HERE = "sha256:" + "2" * 64
THERE = "sha256:" + "3" * 64
REPLICATES = 6
SHOWN = "/host/other"
STUDY = "studies/rate-check/study.toml"
SPREAD = (-1.0, -0.6, -0.2, 0.2, 0.6, 1.0)
"""The replicates' made-up scatter, symmetric so that it leaves the mean."""


def edit(path: Path, old: str, new: str) -> None:
    """Replace text that a file has once."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, (path.name, old)
    path.write_text(text.replace(old, new), encoding="utf-8")


class Two:
    """Two machines' data stores for one study; `forge` runs on the first."""

    def __init__(self, root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
        """Set up the repo, both stores and the environment's marker."""
        self.repo = root / "repo"
        for name in ("catalog", "studies"):
            shutil.copytree(EXAMPLES / name, self.repo / name)
        edit(self.repo / STUDY, "replicates = 3", f"replicates = {REPLICATES}")
        git(self.repo, "init", "-q")
        commit_all(self.repo)
        self.stores = {HERE: root / "here", THERE: root / "there"}
        for store in self.stores.values():
            store.mkdir()
            init_store(store, "the test's store")
        markers = root / "markers"
        markers.mkdir()
        (markers / "environment").touch()
        self.monkeypatch = monkeypatch
        monkeypatch.setattr(cli, "REPO", self.repo)
        monkeypatch.setattr(cli, "MARKERS", markers)
        self.use(HERE)

    def use(self, environment: str) -> None:
        """Run forge on one of the two machines."""
        self.monkeypatch.setenv("FORGE_ENVIRONMENT_ID", environment)
        self.monkeypatch.setenv("FORGE_DATA_STORE", str(self.stores[environment]))

    def complete(
        self, environment: str, *, spread: float, shift: float = 0.0, slow: float = 0.0
    ) -> None:
        """Complete the study's runs: `slow` shifts the second variation alone."""
        store = self.stores[environment]
        study = load_study(self.repo, "rate-check")
        for run in make_plan(study, store, environment).runs:
            own = shift + (0.0 if run.variation.endswith("-0.05") else slow)
            factor = (1 + own) * (1 + spread * SPREAD[run.replicate - 1])
            complete_run(store, run.inputs, series(4e6 * factor, 2e9 * factor))

    def results(self, capsys: pytest.CaptureFixture[str]) -> Path:
        """Compute the other machine's results, where the script mounts them."""
        self.use(THERE)
        assert cli.main(["results", "rate-check"]) == 0
        self.use(HERE)
        capsys.readouterr()
        [folder] = (self.stores[THERE] / "results" / "rate-check").iterdir()
        self.monkeypatch.setattr(cli, "AGAINST", folder)
        return folder


@pytest.fixture
def two(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Two:
    """Return the two machines, without any run yet."""
    return Two(tmp_path, monkeypatch)


def compared(capsys: pytest.CaptureFixture[str]) -> tuple[int, str, list[str]]:
    """Run the command: its exit code, its output and its errors."""
    code = cli.main(["compare", "rate-check", "--against", SHOWN])
    found = capsys.readouterr()
    return code, found.out, found.err.splitlines()


@pytest.mark.req("REPRO-6")
def test_sets_that_agree_pass(two: Two, capsys: pytest.CaptureFixture[str]) -> None:
    """Each variation's difference is shown, and nothing is written."""
    two.complete(HERE, spread=0.005, shift=0.001)
    two.complete(THERE, spread=0.005)
    two.results(capsys)
    before = sorted(two.stores[HERE].rglob("*"))
    code, out, errors = compared(capsys)
    assert (code, errors) == (0, [])
    assert sorted(two.stores[HERE].rglob("*")) == before
    lines = out.splitlines()
    assert lines[0] == f"rate-check: {REPLICATES} replicates in {HERE}"
    assert lines[1] == f"against {REPLICATES} replicates in {THERE}"
    names = [v.name for v in load_study(two.repo, "rate-check").variations]
    rows = [line for line in lines if line.startswith("peak_stress")]
    assert len(rows) == 1 + len(names)
    for row, name in zip(rows, ["average", *names], strict=True):
        assert name in row
        assert "+0.1%" in row
        assert row.split()[-1] == "2.0%"
    # The strain at the peak isn't a key metric: shown, without a margin.
    assert any(line.startswith("strain_at_peak") for line in lines)
    assert lines[-1] == "forge: rate-check: every key metric agrees within its margin"


@pytest.mark.req("REPRO-6")
def test_a_difference_too_large_fails(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """A metric fails by its own margin: the modulus's is 5% here."""
    two.complete(HERE, spread=0.005, shift=0.04)
    two.complete(THERE, spread=0.005)
    two.results(capsys)
    code, out, errors = compared(capsys)
    assert code == 1
    assert errors == ["forge: rate-check: peak_stress differs by more than its margin"]
    assert out.count("reaches beyond the margin") == 2  # noqa: PLR2004 - variations


@pytest.mark.req("REPRO-6")
def test_too_few_runs_fail_and_the_message_says_how_many_it_takes(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """The burden of proof is on agreement."""
    two.complete(HERE, spread=0.10)
    two.complete(THERE, spread=0.10)
    two.results(capsys)
    code, _, errors = compared(capsys)
    assert code == 1
    assert len(errors) == 2  # noqa: PLR2004 - both key metrics
    assert errors[0].startswith(
        "forge: rate-check: peak_stress can't be told to agree, for lack of runs"
    )
    assert "replicates in each set" in errors[0]


@pytest.mark.req("REPRO-6")
def test_a_variation_that_differs_is_flagged_even_if_the_average_agrees(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flag is on its row; the metric still passes."""
    two.complete(HERE, spread=0.001, shift=-0.015, slow=0.03)
    two.complete(THERE, spread=0.001)
    two.results(capsys)
    code, out, _ = compared(capsys)
    assert code == 0
    flagged = [row.split()[:2] for row in out.splitlines() if "beyond" in row]
    assert flagged == []
    edit(
        two.repo / STUDY,
        '  "peak_stress",',
        '  { name = "peak_stress", margin = 0.01, reason = "test" },',
    )
    code, out, _ = compared(capsys)
    assert code == 0
    flagged = [row.split()[:2] for row in out.splitlines() if "beyond" in row]
    assert [metric for metric, _ in flagged] == ["peak_stress", "peak_stress"]


@pytest.mark.req("REPRO-6")
def test_other_analysis_code_is_mentioned(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """A metric may have been computed differently then."""
    two.complete(HERE, spread=0.005)
    two.complete(THERE, spread=0.005)
    two.results(capsys)
    two.monkeypatch.setattr(cli, "analysis_fingerprint", lambda _: "0" * 64)
    _, out, _ = compared(capsys)
    assert "another version of the analysis code" in out


# Refusals: sets that can't be compared.


@pytest.mark.req("REPRO-6")
def test_a_studys_own_runs_are_refused(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """They'd agree with themselves whatever they are."""
    two.complete(HERE, spread=0.005)
    assert cli.main(["results", "rate-check"]) == 0
    capsys.readouterr()
    [folder] = (two.stores[HERE] / "results" / "rate-check").iterdir()
    two.monkeypatch.setattr(cli, "AGAINST", folder)
    code, _, errors = compared(capsys)
    assert code == 1
    assert errors == [
        (
            f"forge: {SHOWN} holds 12 runs of this study's own, which can't show"
            " that others agree with them"
        )
    ]


@pytest.mark.req("REPRO-6", "DATA-3")
def test_changed_results_are_refused(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """Their table doesn't match the checksum in their record."""
    two.complete(HERE, spread=0.005)
    two.complete(THERE, spread=0.005)
    folder = two.results(capsys)
    with (folder / "metrics.csv").open("a") as table:
        table.write("\n")
    code, _, [error] = compared(capsys)
    assert code == 1
    assert error.startswith(f"forge: {SHOWN}/metrics.csv doesn't match its checksum")


@pytest.mark.req("REPRO-6")
def test_other_variations_are_refused(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """The study's config changed since the other set was made."""
    two.complete(THERE, spread=0.005)
    two.results(capsys)
    edit(two.repo / STUDY, "-0.005 ", "-0.004 ")
    code, _, [error] = compared(capsys)
    assert code == 1
    assert "has other variations than rate-check has now" in error


@pytest.mark.req("REPRO-6")
def test_a_set_without_two_whole_replicates_is_refused(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """The message says which set lacks them."""
    two.complete(THERE, spread=0.005)
    two.results(capsys)
    code, _, errors = compared(capsys)
    assert code == 1
    assert errors == [
        (
            "forge: the study has 0 replicate(s) complete in every variation;"
            " a comparison needs at least 2"
        )
    ]


@pytest.mark.req("REPRO-6")
def test_a_key_metric_that_doesnt_exist_is_named(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """With those that do."""
    edit(two.repo / STUDY, '  "peak_stress",', '  "toughness",')
    code, _, [error] = compared(capsys)
    assert code == 1
    assert "no metric 'toughness'" in error
    assert "peak_stress" in error


@pytest.mark.req("REPRO-6")
def test_margins_refuses_a_key_metric_that_doesnt_exist(two: Two) -> None:
    """Loading a study refuses it first, so only settings from elsewhere get here."""
    settings = load_study(two.repo, "rate-check").config.study
    changed = settings.model_copy(update={"key_metrics": ["toughness"]})
    with pytest.raises(ResultsError, match="no metric 'toughness' to compare"):
        margins(changed, COMPRESSION)


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize("argv", [(), ("--aga", "x")], ids=["missing", "shortened"])
def test_against_is_needed_in_full(argv: tuple[str, ...]) -> None:
    """The script looks for it in full, to mount its folder."""
    with pytest.raises(SystemExit) as stopped:
        cli.main(["compare", "rate-check", *argv])
    assert stopped.value.code == 2  # noqa: PLR2004 - a usage error (§5.5)


# The plan's warning.


@pytest.mark.req("REPRO-6")
def test_forge_plan_warns_of_too_few_runs(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """For each key metric by its own margin, and beside the JSON document."""
    two.complete(HERE, spread=0.03)
    for options in ([], ["--json"]):
        assert cli.main(["plan", "rate-check", *options]) == 0
        found = capsys.readouterr()
        [warning] = found.err.splitlines()
        assert warning.startswith("forge: warning: peak_stress scatters by 2.2% over 6")
        assert "and the study has 6" in warning
        if options:
            assert json.loads(found.out)


@pytest.mark.req("REPRO-6")
@pytest.mark.parametrize("done", [False, True], ids=["no run yet", "enough runs"])
def test_forge_plan_doesnt_warn_otherwise(
    two: Two, capsys: pytest.CaptureFixture[str], *, done: bool
) -> None:
    """Without two replicates, the scatter isn't known."""
    if done:
        two.complete(HERE, spread=0.005)
    assert cli.main(["plan", "rate-check"]) == 0
    assert capsys.readouterr().err == ""


@pytest.mark.req("REPRO-6")
def test_forge_plan_still_plans_when_it_cant_tell(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """The warning says why: here, a run's curve is too short to have metrics."""
    store = two.stores[HERE]
    run = make_plan(load_study(two.repo, "rate-check"), store, HERE).runs[0]
    complete_run(store, run.inputs, series(4e6, 2e9, rows=2))
    assert cli.main(["plan", "rate-check"]) == 0
    found = capsys.readouterr()
    assert "12 runs" in found.out
    assert found.err.startswith(
        "forge: warning: can't tell whether its runs are enough"
    )
    assert run.inputs.run_id in found.err


@pytest.mark.req("REPRO-6", "DATA-7")
def test_metrics_read_back_are_those_of_the_runs(
    two: Two, capsys: pytest.CaptureFixture[str]
) -> None:
    """To the last digit, whichever of the two ways they're read."""
    two.complete(THERE, spread=0.03)
    folder = two.results(capsys)
    study = load_study(two.repo, "rate-check")
    plan = make_plan(study, two.stores[THERE], THERE)
    direct = run_metrics(two.stores[THERE], cli.planned_study(study, plan))
    identity, table = results_metrics(folder, SHOWN)
    assert table == direct
    assert identity.environment == THERE
    with (folder / "metrics.csv").open() as file:
        assert len(list(csv.DictReader(file))) == len(plan.runs)
