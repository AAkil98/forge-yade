# SPDX-License-Identifier: MIT
"""Unit tests of the forge commands, src/forge_yade/cli.py.

The tests of `forge test` replace its checks with stand-ins that record that
they ran, so no test runs the real tiers from inside the tiers.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from forge_yade import cli
from forge_yade.schemas.run_directory import PackingInputs, RunInputs
from forge_yade.store.layout import init_store

if TYPE_CHECKING:
    from collections.abc import Callable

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


def git(repo: Path, *args: str) -> None:
    """Run git in a test repo."""
    executable = shutil.which("git")
    assert executable is not None, "git isn't installed"
    subprocess.run(  # noqa: S603 - arguments built by this test
        [executable, "-C", str(repo), *args], check=True, capture_output=True
    )


def commit(repo: Path, name: str, text: str) -> None:
    """Write a file into a test repo, and commit it."""
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(
        repo,
        *("-c", "user.name=forge", "-c", "user.email=forge@example.invalid"),
        *("commit", "-q", "--no-gpg-sign", "-m", f"add {name}"),
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a new git repo, with one commit."""
    made = tmp_path / "repo"
    made.mkdir()
    git(made, "init", "-q")
    commit(made, "README.md", "A test repo.\n")
    return made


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
        f"{shown}: variation 1 protocol.strain_rate = 1: Input should be less than 0",
        (
            f"{shown}: variation 2 protocol.max_steps = 20000000.0:"
            " Input should be a valid integer"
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
    document = json.loads(capsys.readouterr().out)
    assert document["study"] == "rate-check"
    assert [(r["variation"], r["replicate"]) for r in document["runs"]] == [
        (variation, replicate)
        for variation in [
            "protocol.strain_rate=-0.05",
            "protocol.max_steps=20000000, protocol.strain_rate=-0.005",
        ]
        for replicate in range(1, 4)
    ]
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


@pytest.mark.req("QUAL-7")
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


@pytest.mark.req("QUAL-7")
def test_a_secret_in_the_history_is_found(repo: Path) -> None:
    """A secret is found in a commit even after a later commit removed it."""
    assert cli.no_secrets(repo)
    commit(repo, "settings.env", f"GITHUB_TOKEN={FAKE}\n")
    git(repo, "rm", "-q", "settings.env")
    commit(repo, "README.md", "The secret is gone, but stays in the history.\n")
    assert not cli.no_secrets(repo)
