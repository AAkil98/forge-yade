# SPDX-License-Identifier: MIT
"""Unit tests of the forge commands, src/forge_yade/cli.py.

The tests of `forge test` replace its checks with stand-ins that record that
they ran, so no test runs the real tiers from inside the tiers.
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import shutil
import signal
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade import cli
from forge_yade.config.study import load_study
from forge_yade.orchestration.claims import Heartbeat
from forge_yade.orchestration.launch import Launcher
from forge_yade.orchestration.plan import make_plan
from forge_yade.schemas.events import EVENT, Ended, Planned, Started
from forge_yade.schemas.paper import read as read_exhibits
from forge_yade.schemas.plan import PlanAnswer
from forge_yade.schemas.run_directory import Machine, PackingInputs, RunInputs
from forge_yade.schemas.study_results import ResultsAnswer
from forge_yade.store.layout import init_store
from tests.unit import stand_in_yade
from tests.unit.repos import commit, commit_all, git, make_repo
from tests.unit.stores import complete_packing, complete_run, series

if TYPE_CHECKING:
    from collections.abc import Callable

    from forge_yade.orchestration.plan import Plan
    from forge_yade.schemas.events import Event

# The Commands interface's exit code for a usage error (§5.5).
USAGE_ERROR = 2

# The example configs, laid out like the repo's catalog/ and studies/.
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"

# A made-up GitHub token, built only when the tests run, so that scanning
# this repo can't find it. Python would fold `"a" + "b"` into one constant
# in the bytecode cache, but not a name inside an f-string.
BODY = "Zx8kQ2mV7rT4nB1cW9pL3sD6fH0jG5yE8aU2"
FAKE = f"ghp_{BODY}"


@dataclass
class Image:
    """The image a test runs in: its marker files, and the checks that ran."""

    markers: Path
    failing: set[str] = field(default_factory=set)
    ran: list[str] = field(default_factory=list)

    def check(self, name: str) -> Callable[[], bool]:
        """Return a stand-in check that records its name and may fail."""

        def stand_in() -> bool:
            self.ran.append(name)
            return name not in self.failing

        return stand_in


@pytest.fixture
def image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Image:
    """Return the dev image, as forge sees it, with three stand-in checks."""
    markers = tmp_path / "markers"
    markers.mkdir()
    (markers / "environment").touch()
    (markers / "dev").touch()
    made = Image(markers)
    monkeypatch.setattr(cli, "MARKERS", markers)
    monkeypatch.setenv("FORGE_ENVIRONMENT_ID", "sha256:" + "2" * 64)
    monkeypatch.setattr(
        cli, "checks", lambda *_: [(n, made.check(n)) for n in ("one", "two", "three")]
    )
    return made


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a new git repo, with one commit."""
    return make_repo(tmp_path / "repo")


@pytest.mark.req("ARCH-10")
@pytest.mark.usefixtures("image")
@pytest.mark.parametrize(
    "argv",
    [
        [],
        ["frobnicate"],
        ["test", "--integration"],
        ["test", "extra"],
        ["check"],
        ["check", "../studies"],
        ["plan"],
        ["plan", "density-sweep", "--yaml"],
        ["store"],
        ["store", "frobnicate"],
        ["store", "init", "extra"],
        ["run"],
        ["run", "rate-check", "--jobs", "0"],
        ["run", "rate-check", "--jobs", "two"],
        ["run", "rate-check", "--yaml"],
        ["results"],
        ["results", "rate-check", "--rerun-stale"],
        ["paper"],
        ["paper", "build"],
        ["paper", "build", "../demo"],
    ],
    ids=[
        "no command",
        "unknown command",
        "unknown option",
        "extra argument",
        "no study",
        "not a study's name",
        "nothing to plan",
        "unknown plan option",
        "no store action",
        "unknown store action",
        "extra store argument",
        "nothing to run",
        "no jobs",
        "jobs not a number",
        "unknown run option",
        "no results to compute",
        "unknown results option",
        "no paper action",
        "no paper to build",
        "not a paper's name",
    ],
)
def test_a_usage_error_exits_with_2(argv: list[str]) -> None:
    """The Commands interface's exit code for a usage error (§5.5)."""
    with pytest.raises(SystemExit) as stop:
        cli.main(argv)
    assert stop.value.code == USAGE_ERROR


@pytest.mark.req("REPRO-1")
def test_forge_refuses_to_run_without_the_environment_marker(
    image: Image, capsys: pytest.CaptureFixture[str]
) -> None:
    """Outside the environment image, no command runs at all."""
    (image.markers / "environment").unlink()
    assert cli.main(["test"]) == 1
    assert "not in the environment image" in capsys.readouterr().err
    assert image.ran == []


@pytest.mark.req("REPRO-1")
@pytest.mark.parametrize("value", [None, ""], ids=["unset", "empty"])
def test_forge_refuses_to_run_without_an_environment_id(
    image: Image,
    value: str | None,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Only the forge script, which sets the ID, may start forge (ENV-9)."""
    if value is None:
        monkeypatch.delenv("FORGE_ENVIRONMENT_ID")
    else:
        monkeypatch.setenv("FORGE_ENVIRONMENT_ID", value)
    assert cli.main(["test"]) == 1
    assert "no environment ID" in capsys.readouterr().err
    assert image.ran == []


@pytest.mark.req("QUAL-4")
def test_forge_test_refuses_to_run_outside_the_dev_image(
    image: Image, capsys: pytest.CaptureFixture[str]
) -> None:
    """The environment image lacks the test tools, so the tier can't run there."""
    (image.markers / "dev").unlink()
    assert cli.main(["test"]) == 1
    assert "dev image" in capsys.readouterr().err
    assert image.ran == []


@pytest.mark.req("QUAL-5")
@pytest.mark.parametrize(
    ("argv", "tier"), [(["test"], "full"), (["test", "--quick"], "quick")]
)
def test_forge_test_passes_when_every_check_passes(
    image: Image, argv: list[str], tier: str, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each tier runs every check, in order, and says which tier passed."""
    assert cli.main(argv) == 0
    assert image.ran == ["one", "two", "three"]
    assert f"the {tier} tier passed" in capsys.readouterr().out


@pytest.mark.req("QUAL-5")
def test_only_the_full_tier_runs_the_tests_that_use_yade() -> None:
    """The quick tier stays under a minute (§10.1); otherwise the tiers match."""
    quick = [name for name, _ in cli.checks(cli.REPO, "quick")]
    full = [name for name, _ in cli.checks(cli.REPO, "full")]
    assert "simulation tests" not in quick
    after = quick.index("pytest") + 1
    assert full == [*quick[:after], "simulation tests", *quick[after:]]


@pytest.mark.req("QUAL-5")
def test_a_failing_check_fails_forge_test_after_every_check_ran(
    image: Image, capsys: pytest.CaptureFixture[str]
) -> None:
    """A failure blocks the step (exit 1), and every failed check is named."""
    image.failing = {"one", "three"}
    assert cli.main(["test"]) == 1
    assert image.ran == ["one", "two", "three"]
    assert "the full tier failed: one, three" in capsys.readouterr().err


@pytest.fixture
def tests_to_split(tmp_path: Path) -> Path:
    """Return a repo with ten tests; each leaves a file, and refuses to run twice."""
    shutil.copy(cli.REPO / "pyproject.toml", tmp_path)
    (tmp_path / "tests").mkdir()
    shutil.copy(cli.REPO / "tests" / "conftest.py", tmp_path / "tests")
    (tmp_path / "ran").mkdir()
    for name in ("one", "two"):
        (tmp_path / "tests" / f"test_{name}.py").write_text(
            "from pathlib import Path\nimport pytest\n\n"
            "@pytest.mark.parametrize('n', range(5))\n"
            "def test_it(n):\n"
            f"    Path(f'ran/{name}-{{n}}').touch(exist_ok=False)\n"
            f"    assert not Path(f'break-{name}-{{n}}').exists()\n",
            encoding="utf-8",
        )
    return tmp_path


@pytest.mark.req("QUAL-5")
@pytest.mark.parametrize("parts", [1, 3, 4])
def test_split_in_parts_every_test_runs_once(
    tests_to_split: Path, parts: int, capsys: pytest.CaptureFixture[str]
) -> None:
    """Whether or not the tests divide evenly; a part that passes takes one line."""
    assert cli.plain_tests(tests_to_split, parts)
    ran = {path.name for path in (tests_to_split / "ran").iterdir()}
    assert ran == {f"{name}-{n}" for name in ("one", "two") for n in range(5)}
    assert len(capsys.readouterr().out.splitlines()) == parts


@pytest.mark.req("QUAL-5")
def test_a_test_that_fails_in_one_part_fails_them_all(
    tests_to_split: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its part's output is shown, so the test is named; the others still run."""
    (tests_to_split / "break-two-3").touch()
    assert not cli.plain_tests(tests_to_split, 3)
    assert "FAILED tests/test_two.py::test_it[3]" in capsys.readouterr().out
    assert (tests_to_split / "ran" / "one-0").exists()
    assert (tests_to_split / "ran" / "two-4").exists()


# A stand-in for YADE: it notes when it starts and ends, and where its home and
# temporary folders are, and fails for the tests that `break` names.
YADE = """\
#!/bin/sh
for tests in "$@"; do :; done
echo "start $* $HOME $TMPDIR" >> log
sleep 0.2
echo "the output of $tests"
echo "its last line"
echo "end $tests" >> log
[ "$(cat break)" != "$tests" ]
"""


@pytest.fixture
def yade_tests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return a repo with two files of simulation tests, and the stand-in for YADE."""
    folder = tmp_path / "tests" / "simulation"
    folder.mkdir(parents=True)
    for name in ("test_a.py", "test_b.py", "examples.py"):
        (folder / name).touch()
    (tmp_path / "break").touch()
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin" / "yade").write_text(YADE, encoding="utf-8")
    (tmp_path / "bin" / "yade").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}:{os.environ['PATH']}")
    return tmp_path


@pytest.mark.req("QUAL-5", "REPRO-5")
def test_each_file_of_simulation_tests_runs_in_its_own_yade(yade_tests: Path) -> None:
    """On one thread, with folders of its own; the regression tests come after."""
    assert cli.simulation_tests(yade_tests)
    log = (yade_tests / "log").read_text(encoding="utf-8").splitlines()
    started = [line.split() for line in log if line.startswith("start")]
    command = ["start", "-j1", "-n", "-x", "tests/simulation/run.py"]
    assert [line[:5] for line in started] == [command] * 3
    assert {line[5] for line in started[:2]} == {
        "tests/simulation/test_a.py",
        "tests/simulation/test_b.py",
    }
    homes = [line[6] for line in started[:2]]
    assert homes == [line[7] for line in started[:2]]
    assert len({*homes, os.environ.get("HOME")}) == len(started)
    assert log[-2].split()[5] == "tests/regression"
    assert log[-1] == "end tests/regression"


@pytest.mark.req("QUAL-5")
@pytest.mark.parametrize("broken", ["tests/simulation/test_a.py", "tests/regression"])
def test_yade_tests_that_fail_fail_the_check(
    yade_tests: Path, broken: str, capfd: pytest.CaptureFixture[str]
) -> None:
    """The others still run, and what failed shows its whole output."""
    (yade_tests / "break").write_text(broken, encoding="utf-8")
    assert not cli.simulation_tests(yade_tests)
    log = (yade_tests / "log").read_text(encoding="utf-8")
    assert log.count("end ") == len(("test_a", "test_b", "regression"))
    out = capfd.readouterr().out
    assert f"the output of {broken}" in out
    assert "the output of tests/simulation/test_b.py" not in out
    assert "tests/simulation/test_b.py: its last line" in out


@pytest.fixture
def examples(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return a copy of the example configs, as the repo forge check reads."""
    copied = Path(shutil.copytree(EXAMPLES, tmp_path / "examples"))
    monkeypatch.setattr(cli, "REPO", copied)
    return copied


@pytest.mark.req("ARCH-5", "EXP-1")
@pytest.mark.usefixtures("image", "examples")
def test_forge_check_passes_a_valid_study(capsys: pytest.CaptureFixture[str]) -> None:
    """And says how many variations it resolved."""
    assert cli.main(["check", "density-sweep"]) == 0
    assert capsys.readouterr().out == "forge: density-sweep is valid: 3 variations\n"


@pytest.mark.req("EXP-1")
@pytest.mark.usefixtures("image")
def test_forge_check_fails_and_lists_every_problem(
    examples: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One line each, naming its file and where in it."""
    study = examples / "studies/rate-check/study.toml"
    rate, steps = '"protocol.strain_rate" = ', '"protocol.max_steps" = '
    text = study.read_text()
    text = text.replace(f"{rate}-0.05 ", f"{rate}1 ")
    text = text.replace(f"{steps}20_000_000", f"{steps}2e7")
    study.write_text(text)
    assert cli.main(["check", "rate-check"]) == 1
    shown = "forge: studies/rate-check/study.toml"
    assert capsys.readouterr().err.splitlines() == [
        f"{shown}: variation 1 protocol.strain_rate = 1: 1 isn't below 0",
        (
            f"{shown}: variation 2 protocol.max_steps = 20000000.0:"
            " 20000000.0 isn't a whole number, written without a point"
        ),
    ]


@pytest.mark.req("ENV-7")
@pytest.mark.usefixtures("image")
def test_forge_check_refuses_a_study_without_its_computing_needs(
    examples: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """They're stated before anything runs."""
    study = examples / "studies/density-sweep/study.toml"
    before, _, after = study.read_text().partition("[study.computing]\n")
    study.write_text(before + after.partition("\n\n")[2])
    assert cli.main(["check", "density-sweep"]) == 1
    assert "study.computing: Field required" in capsys.readouterr().err


@pytest.mark.req("EXP-3", "REPRO-6")
@pytest.mark.parametrize("command", ["check", "plan", "run"])
def test_a_key_metric_that_doesnt_exist_stops_a_study_before_it_runs(
    image: Image,
    examples: Path,
    store: Path,
    command: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Not only once its runs are compared, hours later."""
    (image.markers / "dev").unlink()
    init_store(store, cli.STORE_SHOWN)
    study = examples / "studies/density-sweep/study.toml"
    text = study.read_text()
    assert text.count('"peak_stress"') == 1
    study.write_text(text.replace('"peak_stress"', '"peak_stres"'))
    assert cli.main([command, "density-sweep"]) == 1
    [error] = capsys.readouterr().err.splitlines()
    assert "study.key_metrics.1: no metric 'peak_stres'" in error
    assert not any((store / "runs").iterdir())


@pytest.mark.req("EXP-1")
@pytest.mark.usefixtures("image", "examples")
def test_forge_check_fails_on_a_study_that_doesnt_exist(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A name that can be a study's, but isn't one."""
    assert cli.main(["check", "no-such-study"]) == 1
    assert "studies/no-such-study/study.toml doesn't exist" in capsys.readouterr().err


@pytest.fixture
def store(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return an empty folder, named by FORGE_DATA_STORE as the script sets it."""
    made = tmp_path / "store"
    made.mkdir()
    monkeypatch.setenv("FORGE_DATA_STORE", str(made))
    return made


@pytest.mark.req("DATA-15")
@pytest.mark.usefixtures("image")
def test_forge_store_init_makes_the_store_then_changes_nothing(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one-time setup's last step, safe to run twice (data-store.md §3)."""
    assert cli.main(["store", "init"]) == 0
    assert "made a data store in FORGE_DATA_STORE's folder" in capsys.readouterr().out
    before = (store / "store.json").read_bytes()
    assert cli.main(["store", "init"]) == 0
    assert "a data store already; nothing changed" in capsys.readouterr().out
    assert (store / "store.json").read_bytes() == before


@pytest.mark.req("DATA-15")
@pytest.mark.usefixtures("image")
def test_forge_store_init_refuses_a_folder_that_isnt_empty(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The message names the setting, not the container's path for the folder."""
    (store / "notes.txt").write_text("mine")
    assert cli.main(["store", "init"]) == 1
    err = capsys.readouterr().err
    assert err.startswith(f"forge: {cli.STORE_SHOWN} isn't empty: it holds notes.txt")
    assert str(store) not in err
    assert not (store / "store.json").exists()


@pytest.mark.req("DATA-2")
@pytest.mark.usefixtures("image")
def test_forge_store_init_needs_the_data_store_setting(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Only the forge script, which mounts the store, sets it."""
    monkeypatch.delenv("FORGE_DATA_STORE", raising=False)
    assert cli.main(["store", "init"]) == 1
    assert "FORGE_DATA_STORE isn't set" in capsys.readouterr().err


@pytest.mark.req("DATA-15")
@pytest.mark.usefixtures("image", "examples", "store")
def test_forge_plan_refuses_a_folder_that_isnt_a_data_store(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Before it reads anything there."""
    assert cli.main(["plan", "density-sweep"]) == 1
    assert f"{cli.STORE_SHOWN} isn't a data store" in capsys.readouterr().err


@pytest.mark.req("EXP-5", "EXP-7")
@pytest.mark.usefixtures("image", "examples")
def test_forge_plan_lists_each_run_then_the_counts(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A row per run, by variation then replicate, with shortened IDs."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["plan", "density-sweep"]) == 0
    header, *rows = capsys.readouterr().out.splitlines()
    assert header.split() == ["variation", "replicate", "packing", "run", "state"]
    runs, summary = rows[:42], rows[42:]
    materials = ["cc-400-cpm", "cc-600-cpm", "cc-800-cpm"]
    assert [row.split()[:2] for row in runs] == [
        [f"specimen.material={material}", str(replicate)]
        for material in materials
        for replicate in range(1, 15)
    ]
    for row in runs:
        packing, run, state = row.split()[2:]
        assert (len(packing), len(run), state) == (cli.SHORT_ID, cli.SHORT_ID, "new")
    assert summary == [
        "",
        "density-sweep: 3 variations of 14 replicates: 42 runs from 14 packings",
        "packings: 14 new",
        "runs: 42 new",
    ]


@pytest.mark.req("EXP-5")
@pytest.mark.usefixtures("image", "examples")
def test_forge_plan_json_shows_every_input_in_full(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """As the launcher will write them, each read back by its schema."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["plan", "rate-check", "--json"]) == 0
    printed = capsys.readouterr().out
    assert PlanAnswer.model_validate_json(printed).runs[0].expected_time is None
    document = json.loads(printed)
    assert document["study"] == "rate-check"
    assert [(r["variation"], r["replicate"]) for r in document["runs"]] == [
        (variation, replicate)
        for variation in [
            "protocol.strain_rate=-0.05",
            "protocol.max_steps=20000000, protocol.strain_rate=-0.005",
        ]
        for replicate in range(1, 4)
    ]
    assert [r["variation_label"] for r in document["runs"][::3]] == RATE_LABELS
    for run in document["runs"]:
        inputs = RunInputs.model_validate_json(json.dumps(run["inputs"]))
        assert (run["run_id"], run["packing_id"], run["state"]) == (
            inputs.run_id,
            inputs.identity.packing_id,
            "new",
        )
    used = {run["packing_id"] for run in document["runs"]}
    assert {packing["packing_id"] for packing in document["packings"]} == used
    for packing in document["packings"]:
        read = PackingInputs.model_validate_json(json.dumps(packing["inputs"]))
        assert (packing["packing_id"], packing["state"]) == (read.packing_id, "new")


@pytest.mark.req("EXP-1")
@pytest.mark.usefixtures("image", "examples")
def test_forge_plan_fails_on_a_study_that_doesnt_exist(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Its configs are checked before anything is planned."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["plan", "no-such-study"]) == 1
    assert "studies/no-such-study/study.toml doesn't exist" in capsys.readouterr().err


@pytest.mark.req("QUAL-7", "DATA-1")
def test_a_file_of_1_mb_or_more_in_git_is_found(
    repo: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Files in git count from exactly 1 MB; untracked files don't count."""
    assert cli.no_large_files(repo)
    (repo / "under.bin").write_bytes(b"\0" * (cli.MAX_FILE_BYTES - 1))
    (repo / "at.bin").write_bytes(b"\0" * cli.MAX_FILE_BYTES)
    (repo / "untracked.bin").write_bytes(b"\0" * cli.MAX_FILE_BYTES)
    git(repo, "add", "under.bin", "at.bin")
    assert cli.large_files(repo) == ["at.bin"]
    assert not cli.no_large_files(repo)
    assert "at.bin" in capsys.readouterr().err


@pytest.mark.req("QUAL-7", "SCOPE-1")
def test_a_secret_in_the_history_is_found(repo: Path) -> None:
    """A secret is found in a commit even after a later commit removed it."""
    assert cli.no_secrets(repo)
    commit(repo, "settings.env", f"GITHUB_TOKEN={FAKE}\n")
    git(repo, "rm", "-q", "settings.env")
    commit(repo, "README.md", "The secret is gone, but stays in the history.\n")
    assert not cli.no_secrets(repo)


@pytest.mark.req("QUAL-7", "SCOPE-1")
def test_a_secret_is_found_before_its_commit(repo: Path) -> None:
    """Once it's staged, which is when the pre-commit hook looks (QUAL-5)."""
    (repo / "settings.env").write_text(f"GITHUB_TOKEN={FAKE}\n", encoding="utf-8")
    assert cli.no_secrets(repo)
    git(repo, "add", "settings.env")
    assert not cli.no_secrets(repo)


# Tests of forge run, for decision 0012. YADE is played by the stand-in
# of tests/unit/stand_in_yade.py.

RATE_PACKINGS, RATE_RUNS = 3, 6
"""The example rate check's packings and runs: 2 variations of 3 replicates."""

RATE_LABELS = ["Strain rate -0.05 1/s", "Strain rate -0.005 1/s, Step limit 20,000,000"]
"""What sets its two variations apart, for people."""


@pytest.fixture
def environment(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return the environment image's markers, with the stand-in as YADE."""
    markers = tmp_path / "environment-markers"
    markers.mkdir()
    (markers / "environment").touch()
    monkeypatch.setattr(cli, "MARKERS", markers)
    monkeypatch.setenv("FORGE_ENVIRONMENT_ID", "sha256:" + "2" * 64)
    stand_in = Path(stand_in_yade.__file__)
    monkeypatch.setattr(cli, "YADE", (sys.executable, str(stand_in)))
    return markers


@pytest.fixture
def committed(examples: Path) -> Path:
    """Return the example configs, committed in a git repo, as runs record it."""
    git(examples, "init", "-q")
    commit_all(examples)
    return examples


def ran(capsys: pytest.CaptureFixture[str]) -> tuple[list[str], list[str]]:
    """Return what forge run printed: a line per launch, then the summary."""
    lines = capsys.readouterr().out.splitlines()
    reports = [line for line in lines if line.startswith("forge: ")]
    return reports, lines[len(reports) :]


@pytest.mark.req("EXP-9", "EXP-10")
@pytest.mark.usefixtures("environment")
def test_forge_run_makes_a_studys_packings_then_its_runs(
    committed: Path, store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A line for each as it ends, then the counts; the runs record the code."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["run", "rate-check", "--jobs", "2"]) == 0
    reports, summary = ran(capsys)
    packings = [line for line in reports if line.startswith("forge: packing ")]
    runs = [line for line in reports if line.startswith("forge: run ")]
    assert (len(packings), len(runs)) == (RATE_PACKINGS, RATE_RUNS)
    assert all(
        re.fullmatch(r"forge: packing [0-9a-f]{12}: complete", p) for p in packings
    )
    shown = r"forge: run [0-9a-f]{12} \(protocol\.[^)]+, replicate [123]\): complete"
    assert all(re.fullmatch(shown, line) for line in runs)
    assert summary == ["packings: 3 complete", "runs: 6 complete"]
    head = git(committed, "rev-parse", "HEAD").strip()
    for record in (store / "runs").glob("*/provenance.json"):
        code = json.loads(record.read_text())["code"]
        assert code == {"commit": head, "uncommitted": False}


@pytest.mark.req("EXP-11")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_run_exits_with_1_while_runs_have_failed(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Saying why each failed; then until they're retried, and pass."""
    init_store(store, cli.STORE_SHOWN)
    monkeypatch.setenv("STAND_IN_RUN", "step-limit")
    assert cli.main(["run", "rate-check"]) == 1
    reports, summary = ran(capsys)
    failed = [line for line in reports if "failed (step-limit at step 200)" in line]
    assert len(failed) == RATE_RUNS
    assert summary == ["packings: 3 complete", "runs: 6 failed"]
    monkeypatch.setenv("STAND_IN_RUN", "complete")
    assert cli.main(["run", "rate-check"]) == 1
    reports, summary = ran(capsys)
    assert reports == []
    assert summary == [
        "rate-check: nothing to launch",
        "6 runs failed, left alone: forge run --retry-failed retries them",
    ]
    assert cli.main(["run", "rate-check", "--retry-failed"]) == 0
    assert ran(capsys)[1] == ["runs: 6 complete"]


def told(capsys: pytest.CaptureFixture[str]) -> tuple[Planned, list[Event]]:
    """Return what forge run --json printed: the first event, then the others."""
    first, *others = map(EVENT.validate_json, capsys.readouterr().out.splitlines())
    assert isinstance(first, Planned)
    return first, others


@pytest.mark.req("APP-30", "EXP-9")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_run_json_tells_each_start_and_each_end(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """After what will be launched, and nothing but events."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["run", "rate-check", "--jobs", "2", "--json"]) == 0
    first, events = told(capsys)
    assert first.study == "rate-check"
    assert (len(first.packings), len(first.runs)) == (RATE_PACKINGS, RATE_RUNS)
    assert {run.packing_id for run in first.runs} == set(first.packings)
    assert {run.replicate for run in first.runs} == {1, 2, 3}
    ids = [*first.packings, *(run.run_id for run in first.runs)]
    started = [event.id for event in events if isinstance(event, Started)]
    ended = [event for event in events if isinstance(event, Ended)]
    assert sorted(started) == sorted(event.id for event in ended) == sorted(ids)
    assert {event.state for event in ended} == {"complete"}
    order = [(event.id, event.event) for event in events if event.event != "planned"]
    assert all(
        order.index((one, "started")) < order.index((one, "ended")) for one in ids
    )
    assert cli.main(["run", "rate-check", "--json"]) == 0
    first, events = told(capsys)
    assert (first.packings, first.runs, events) == ((), (), [])


@pytest.mark.req("APP-30", "EXP-11")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_run_json_says_why_a_run_failed(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """And only retries it on request, as without --json."""
    init_store(store, cli.STORE_SHOWN)
    monkeypatch.setenv("STAND_IN_RUN", "step-limit")
    assert cli.main(["run", "rate-check", "--json"]) == 1
    _, events = told(capsys)
    why = [event.failure for event in events if isinstance(event, Ended)][-1]
    assert why is not None
    assert (why.reason, why.step) == ("step-limit", 200)
    monkeypatch.setenv("STAND_IN_RUN", "complete")
    assert cli.main(["run", "rate-check", "--json"]) == 1
    assert told(capsys)[0].runs == ()
    assert cli.main(["run", "rate-check", "--json", "--retry-failed"]) == 0
    assert len(told(capsys)[0].runs) == RATE_RUNS


@pytest.mark.req("APP-30")
@pytest.mark.usefixtures("environment", "committed", "store")
def test_forge_run_json_leaves_a_problem_to_the_error_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """In words, as without --json: here, a folder that isn't a data store."""
    assert cli.main(["run", "rate-check", "--json"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("forge: ")


@pytest.mark.req("APP-30", "EXP-10")
@pytest.mark.usefixtures("environment", "committed")
def test_the_runs_go_on_when_nobody_reads_the_events(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As when the app that started them has crashed."""
    init_store(store, cli.STORE_SHOWN)
    reads, writes = os.pipe()
    os.close(reads)
    with os.fdopen(writes, "w", encoding="utf-8") as unread:
        monkeypatch.setattr(sys, "stdout", unread)
        assert cli.main(["run", "rate-check", "--jobs", "2", "--json"]) == 0
    assert len(list((store / "runs").glob("*/provenance.json"))) == RATE_RUNS


@pytest.mark.req("REPRO-1", "QUAL-4")
@pytest.mark.usefixtures("image", "examples", "store")
def test_forge_run_refuses_to_run_in_the_dev_image(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Runs record the environment they ran in, which the dev image isn't."""
    assert cli.main(["run", "rate-check"]) == 1
    assert "runs in the environment image, not the dev image" in capsys.readouterr().err


@pytest.mark.req("EXP-10")
def test_sigint_or_sigterm_stops_the_launcher_until_forge_run_ends(
    tmp_path: Path,
) -> None:
    """Then the signals' handlers are what they were."""
    machine = Machine(
        architecture="arm64", cpu="a test CPU", cpus=1, memory=1, os="Linux"
    )
    launcher = Launcher(tmp_path, tmp_path, machine, Heartbeat())
    before = [signal.getsignal(number) for number in cli.STOPPING]
    with cli.stopped_by_signals(launcher) as received:
        os.kill(os.getpid(), signal.SIGTERM)
        os.kill(os.getpid(), signal.SIGINT)
    assert received == [signal.SIGTERM, signal.SIGINT]
    assert launcher.stopped
    assert [signal.getsignal(number) for number in cli.STOPPING] == before


class StopsAtTheFirstEvent(io.StringIO):
    """An output whose reader stops forge as soon as it hears from it."""

    def write(self, text: str) -> int:
        """Send the signal that the app's Stop sends."""
        if '"planned"' in text:
            os.kill(os.getpid(), signal.SIGTERM)
        return super().write(text)


@pytest.mark.req("APP-30", "EXP-10")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_run_can_be_stopped_from_its_first_event_on(
    store: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A signal that came before forge listens would be lost, or kill it."""
    init_store(store, cli.STORE_SHOWN)
    lost: list[int] = []
    before = signal.signal(signal.SIGTERM, lambda number, _frame: lost.append(number))
    try:
        monkeypatch.setattr(sys, "stdout", StopsAtTheFirstEvent())
        assert cli.main(["run", "rate-check", "--json"]) == 128 + signal.SIGTERM
    finally:
        signal.signal(signal.SIGTERM, before)
    assert lost == []
    assert not list((store / "runs").glob("*/provenance.json"))


# Tests of forge results, for DATA-7 and decision 0013.


def rate_check(store: Path, environment: str | None = None) -> Plan:
    """Return the example rate check's plan, in this environment or another."""
    environment = environment or os.environ["FORGE_ENVIRONMENT_ID"]
    return make_plan(load_study(EXAMPLES, "rate-check"), store, environment)


def completed(store: Path, count: int) -> None:
    """Complete the example rate check's first `count` runs, with made-up curves."""
    for index, run in enumerate(rate_check(store).runs[:count]):
        complete_run(store, run.inputs, series(4e6 + 1e5 * index, 2e9))


@pytest.mark.req("DATA-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_computes_results_then_finds_them(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """From the complete runs alone: nothing is launched, and no run changes."""
    init_store(store, cli.STORE_SHOWN)
    completed(store, RATE_RUNS)
    runs = sorted((store / "runs").rglob("*"))

    def no_launcher(*_: object, **__: object) -> None:
        message = "forge results launched a run"
        raise AssertionError(message)

    monkeypatch.setattr(cli, "Launcher", no_launcher)
    assert cli.main(["results", "rate-check"]) == 0
    first, summary = capsys.readouterr().out.splitlines()
    assert re.fullmatch(r"forge: results/rate-check/[0-9a-f]{64}: made", first)
    assert summary == "from 6 of 6 planned runs"
    assert cli.main(["results", "rate-check"]) == 0
    shown = first.removesuffix("made") + "already there, unchanged"
    assert capsys.readouterr().out.splitlines() == [shown, summary]
    assert sorted((store / "runs").rglob("*")) == runs


@pytest.mark.req("DATA-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_says_which_runs_it_left_out(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Those not complete, by state."""
    init_store(store, cli.STORE_SHOWN)
    completed(store, 4)
    assert cli.main(["results", "rate-check"]) == 0
    assert capsys.readouterr().out.splitlines()[1:] == [
        "from 4 of 6 planned runs",
        "left out, not complete: 2 new",
    ]


@pytest.mark.req("DATA-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_fails_without_complete_runs(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """And writes nothing."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["results", "rate-check"]) == 1
    assert "rate-check has no complete runs" in capsys.readouterr().err
    assert not any((store / "results").iterdir())


def answered(capsys: pytest.CaptureFixture[str]) -> ResultsAnswer:
    """Return what forge results --json printed: nothing else, and no null."""
    printed = capsys.readouterr().out
    answer = ResultsAnswer.model_validate_json(printed)
    assert printed == answer.model_dump_json(indent=2, exclude_none=True) + "\n"
    return answer


@pytest.mark.req("APP-30", "DATA-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_json_holds_what_the_results_folder_does(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """To the last digit: each run's values, and each variation's statistics."""
    init_store(store, cli.STORE_SHOWN)
    completed(store, 4)
    assert cli.main(["results", "rate-check", "--json"]) == 0
    answer = answered(capsys)
    (folder,) = (store / "results" / "rate-check").iterdir()
    found = (answer.study, answer.test, answer.results_id)
    assert found == ("rate-check", "uniaxial-compression", folder.name)
    runs = [
        [run.run_id, one.name, str(run.replicate), *map(repr, run.values.values())]
        for one in answer.variations
        for run in one.runs
        if run.values is not None
    ]
    header, *rows = csv.reader((folder / "metrics.csv").open(encoding="utf-8"))
    assert runs == rows
    names = header[3:]
    lines = csv.DictReader((folder / "statistics.csv").open(encoding="utf-8"))
    for one, line in zip(answer.variations, lines, strict=True):
        assert line["variation"] == one.name
        for statistic, values in (("mean", one.mean), ("std", one.std)):
            shown = [line[f"{name}_{statistic}"] for name in names]
            told = [repr((values or {}).get(name, "")).strip("'") for name in names]
            assert told == shown
    assert [one.label for one in answer.variations] == RATE_LABELS
    # The second variation has one complete run, so a mean and no scatter.
    assert [one.std is None for one in answer.variations] == [False, True]


@pytest.mark.req("APP-30", "EXP-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_json_says_what_isnt_in_the_results(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each run that isn't done, with what it needs, like forge plan."""
    init_store(store, cli.STORE_SHOWN)
    completed(store, 1)
    monkeypatch.setenv("STAND_IN_RUN", "step-limit")
    assert cli.main(["run", "rate-check"]) == 1
    capsys.readouterr()
    assert cli.main(["results", "rate-check", "--json"]) == 0
    first, second = answered(capsys).variations
    assert [run.state for run in first.runs] == ["done", "failed", "failed"]
    assert [run.replicate for run in first.runs] == [1, 2, 3]
    assert {run.state for run in second.runs} == {"failed"}
    assert (second.mean, second.std) == (None, None)


@pytest.mark.req("APP-30", "DATA-7")
@pytest.mark.usefixtures("environment", "committed")
def test_forge_results_json_answers_before_any_run_is_done(
    store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """That there are none yet is an answer. It writes nothing."""
    init_store(store, cli.STORE_SHOWN)
    assert cli.main(["results", "rate-check", "--json"]) == 0
    answer = answered(capsys)
    assert answer.results_id is None
    states = [run.state for one in answer.variations for run in one.runs]
    assert states == ["new"] * RATE_RUNS
    assert not any((store / "results").iterdir())


@pytest.mark.req("APP-30")
@pytest.mark.usefixtures("environment", "committed", "store")
def test_forge_results_json_leaves_a_problem_to_the_error_output(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """In words, as without --json: here, a folder that isn't a data store."""
    assert cli.main(["results", "rate-check", "--json"]) == 1
    printed = capsys.readouterr()
    assert printed.out == ""
    assert printed.err.startswith("forge: ")


@pytest.mark.req("REPRO-1")
@pytest.mark.usefixtures("image", "examples", "store")
def test_forge_results_refuses_to_run_in_the_dev_image(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Results record the environment they were computed in."""
    assert cli.main(["results", "rate-check"]) == 1
    assert "results runs in the environment image" in capsys.readouterr().err


# Tests of forge paper build, for PAPER-7. The paper is the example one, with
# the example rate check; the script compiles its manuscript
# (tests/script/test_forge.py).

PAPER = """
def build(exhibits):
    exhibits.value(
        "peakStress", "rate-check", "protocol.strain_rate=-0.05", "peak_stress", "MPa"
    )
"""


@pytest.fixture
def paper(examples: Path, store: Path) -> Path:
    """Return the example paper's folder, in a committed repo, with a store."""
    folder = examples / "papers" / "demo"
    (folder / "exhibits.py").write_text(PAPER)
    config = folder / "paper.toml"
    config.write_text(config.read_text().replace("example-journal", "elsevier"))
    git(examples, "init", "-q")
    commit_all(examples)
    init_store(store, cli.STORE_SHOWN)
    return folder


@pytest.mark.req("PAPER-7", "DATA-7")
@pytest.mark.usefixtures("environment")
def test_forge_paper_build_rebuilds_every_exhibit(
    paper: Path, store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """From the complete runs alone: the results they need are computed."""
    completed(store, RATE_RUNS)
    assert not any((store / "results").iterdir())
    assert cli.main(["paper", "build", "demo"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "forge: papers/demo/exhibits: peakStress (value)"
    ]
    [results] = (store / "results" / "rate-check").iterdir()
    [exhibit] = read_exhibits(paper / "exhibits" / "provenance.json").exhibits
    assert set(exhibit.read.results) == {results.name}
    # Building again finds the results there, and changes nothing.
    assert cli.main(["paper", "build", "demo"]) == 0
    assert list((store / "results" / "rate-check").iterdir()) == [results]


def elsewhere(store: Path) -> None:
    """Complete the last run in another environment, and the others in this one."""
    completed(store, RATE_RUNS - 1)
    run = rate_check(store, "sha256:" + "3" * 64).runs[-1]
    complete_run(store, run.inputs, series(4e6, 2e9))


@pytest.mark.req("PAPER-7", "EXP-7")
@pytest.mark.usefixtures("environment")
@pytest.mark.parametrize(
    ("fill", "problem"),
    [
        (
            lambda store: completed(store, 4),
            "2 of 6 runs not run yet in this environment: forge run rate-check",
        ),
        (
            elsewhere,
            "1 of 6 runs not run yet in this environment: forge run rate-check",
        ),
    ],
    ids=["incomplete", "another-environment"],
)
def test_forge_paper_build_checks_the_studies_first(
    paper: Path,
    store: Path,
    capsys: pytest.CaptureFixture[str],
    fill: Callable[[Path], None],
    problem: str,
) -> None:
    """Every run is done, in this environment; if not, nothing is written."""
    fill(store)
    assert cli.main(["paper", "build", "demo"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        f"forge: demo: rate-check: {problem} comes first"
    ]
    assert not any((store / "results").iterdir())
    assert not (paper / "exhibits").exists()


@pytest.mark.req("PAPER-7", "EXP-7")
@pytest.mark.usefixtures("environment", "paper")
def test_forge_paper_build_refuses_stale_runs(
    store: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Those that older simulation code ran."""
    with monkeypatch.context() as older:
        fingerprint = "forge_yade.orchestration.plan.run_fingerprint"
        older.setattr(fingerprint, lambda *_: "0" * 64)
        for packing in rate_check(store).packings:
            complete_packing(store, packing.inputs)
        completed(store, RATE_RUNS)
    assert cli.main(["paper", "build", "demo"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        (
            "forge: demo: rate-check: 6 of 6 runs stale:"
            " forge run rate-check --rerun-stale comes first"
        )
    ]


@pytest.mark.req("PAPER-7", "REPRO-9")
@pytest.mark.usefixtures("environment")
def test_forge_paper_build_needs_committed_code(
    paper: Path, store: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Checked before results are computed, which would keep the mark for good."""
    completed(store, RATE_RUNS)
    (paper / "exhibits.py").write_text(PAPER + "# changed\n")
    assert cli.main(["paper", "build", "demo"]) == 1
    assert capsys.readouterr().err.splitlines() == [
        "forge: demo: the repo has uncommitted changes: commit them first (REPRO-9)"
    ]
    assert not any((store / "results").iterdir())


@pytest.mark.req("PAPER-6")
@pytest.mark.usefixtures("environment", "paper")
def test_forge_paper_build_fails_on_a_paper_that_doesnt_exist(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A name that can be a paper's, but isn't one."""
    assert cli.main(["paper", "build", "no-such-paper"]) == 1
    assert "papers/no-such-paper/paper.toml doesn't exist" in capsys.readouterr().err


@pytest.mark.req("REPRO-1")
@pytest.mark.usefixtures("image", "paper")
def test_forge_paper_build_refuses_to_run_in_the_dev_image(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Exhibits record the environment that built them."""
    assert cli.main(["paper", "build", "demo"]) == 1
    assert "paper build runs in the environment image" in capsys.readouterr().err
