# SPDX-License-Identifier: MIT
"""Unit tests of the fingerprints of the code behind runs, results and exhibits.

They cover src/forge_yade/provenance/fingerprint.py on a made-up package in a
temporary folder, laid out like the real one, and on the real package once.
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import pytest

from forge_yade.config.plugins import read_kind
from forge_yade.provenance.fingerprint import (
    analysis_files,
    analysis_fingerprint,
    exhibits_files,
    exhibits_fingerprint,
    packing_files,
    packing_fingerprint,
    run_files,
    run_fingerprint,
)
from tests.unit.kinds import COMPRESSION, copy_compression

if TYPE_CHECKING:
    from pathlib import Path

# The made-up package: its files and their contents. The simulation code
# imports `schemas.catalog`, which imports `schemas.base`. Only the contact
# model imports `schemas.contacts`, through a relative import, and only one that
# no run here uses imports `schemas.results`.
FILES = {
    "__init__.py": "",
    "analysis/__init__.py": "",
    "analysis/results.py": "from forge_yade.schemas.results import RUN_COLUMNS\n",
    "cli.py": "# commands, not simulation code\n",
    "exhibits/__init__.py": "",
    "exhibits/builders.py": "# builders\n",
    "exhibits/styles/one.mplstyle": "font.size: 7\n",
    "exhibits/styles/other.mplstyle": "font.size: 8\n",
    "orchestration/plan.py": "# planning, not simulation code\n",
    "schemas/__init__.py": "",
    "schemas/base.py": "# a schema\n",
    "schemas/catalog.py": "from forge_yade.schemas.base import Model\n",
    "schemas/contacts.py": "# a contact model's schema\n",
    "schemas/results.py": "from forge_yade.schemas.base import Model\n",
    "sim/__init__.py": "",
    "sim/packing.py": "# packings\n",
    "sim/run.py": "from forge_yade.schemas.catalog import Material\n",
    "sim/contact_models/__init__.py": "",
    "sim/contact_models/cpm.py": "from ...schemas import contacts\n",
    "sim/contact_models/other.py": "from forge_yade.schemas import results\n",
}


@pytest.fixture
def package(tmp_path: Path) -> Path:
    """Return the made-up package."""
    root = tmp_path / "forge_yade"
    for name, text in FILES.items():
        write(root / name, text)
    return root


def write(path: Path, text: str) -> None:
    """Write a file, making its folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def both(package: Path) -> tuple[str, str]:
    """Return a CPM compression run's fingerprint, then a packing's."""
    return (
        run_fingerprint("cpm", COMPRESSION, package),
        packing_fingerprint(package),
    )


@pytest.mark.req("EXP-6", "EXP-8")
def test_a_fingerprint_hashes_each_files_path_and_checksum(package: Path) -> None:
    """As canonical JSON (DATA-6), so anyone can recompute it."""
    counted = [
        "schemas/__init__.py",
        "schemas/base.py",
        "schemas/catalog.py",
        "sim/__init__.py",
        "sim/contact_models/__init__.py",
        "sim/packing.py",
        "sim/run.py",
    ]
    assert packing_files(package) == counted
    files = {name: hashlib.sha256(FILES[name].encode()).hexdigest() for name in counted}
    text = json.dumps(files, sort_keys=True, separators=(",", ":"))
    assert packing_fingerprint(package) == hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.req("EXP-6", "EXP-8")
@pytest.mark.parametrize(
    "name",
    [
        "sim/run.py",
        "sim/packing.py",
        "sim/__init__.py",
        "sim/new.py",
        "schemas/__init__.py",
        "schemas/catalog.py",
        "schemas/base.py",
    ],
)
def test_every_other_file_of_the_simulation_code_counts_for_both(
    package: Path, name: str
) -> None:
    """Any file in sim/, and the schemas it imports, however indirectly (0014)."""
    run, packing = both(package)
    write(package / name, "# changed, or new\n")
    changed_run, changed_packing = both(package)
    assert changed_run != run
    assert changed_packing != packing


@pytest.mark.req("EXP-6", "CONCEPT-2")
@pytest.mark.parametrize(
    "name",
    [
        "sim/contact_models/cpm.py",
        "schemas/contacts.py",
    ],
)
def test_a_runs_contact_model_counts_for_the_run_only(package: Path, name: str) -> None:
    """With the schemas only it imports: packing generation uses none."""
    run, packing = both(package)
    write(package / name, "# changed\n")
    changed_run, changed_packing = both(package)
    assert changed_run != run
    assert changed_packing == packing


@pytest.mark.req("EXP-6", "EXP-8")
@pytest.mark.parametrize(
    "name",
    [
        "sim/contact_models/other.py",
        "sim/contact_models/new.py",
        "schemas/results.py",
        "schemas/new.py",
        "cli.py",
        "orchestration/plan.py",
        "sim/__pycache__/run.cpython-314.pyc",
        "schemas/__pycache__/base.cpython-314.pyc",
        "sim/.DS_Store",
    ],
)
def test_files_that_arent_the_codes_change_neither(package: Path, name: str) -> None:
    """Unused plugins and schemas, other components, and Python's own files.

    `schemas/results.py` is imported only by a contact model the run doesn't
    use. Python writes `__pycache__`, and file browsers hidden files such as
    `.DS_Store`.
    """
    before = both(package)
    write(package / name, "# changed, or new\n")
    assert both(package) == before


@pytest.mark.req("EXP-6", "EXP-8")
@pytest.mark.parametrize(
    "imports",
    [
        "import forge_yade.schemas.results\n",
        "from forge_yade.schemas import results\n",
        "from forge_yade.schemas.results import Results\n",
        "from ..schemas import results\n",
        "from ..schemas.results import Results\n",
        "if TYPE_CHECKING:\n    from forge_yade.schemas.results import Results\n",
        "def run() -> None:\n    from forge_yade.schemas import results\n",
    ],
)
def test_a_schema_counts_once_the_simulation_code_imports_it(
    package: Path, imports: str
) -> None:
    """However the import is written: relative, or for type checkers only."""
    write(package / "sim/run.py", FILES["sim/run.py"] + imports)
    assert "schemas/results.py" in packing_files(package)
    before = both(package)
    write(package / "schemas/results.py", "# changed\n")
    changed_run, changed_packing = both(package)
    assert changed_run != before[0]
    assert changed_packing != before[1]


@pytest.mark.req("EXP-6", "ARCH-9")
@pytest.mark.parametrize(
    ("imports", "module"),
    [
        ("from forge_yade.orchestration import plan\n", "forge_yade.orchestration"),
        ("import forge_yade.cli\n", "forge_yade.cli"),
        ("from .. import cli\n", "forge_yade"),
        ("import forge_yade\n", "forge_yade"),
    ],
)
def test_an_import_from_outside_sim_and_schemas_is_refused(
    package: Path, imports: str, module: str
) -> None:
    """Its code would reach results without counting in the fingerprint."""
    write(package / "sim/run.py", imports)
    message = f"sim/run.py imports {module}: the simulation code imports only"
    with pytest.raises(LookupError, match=message):
        packing_fingerprint(package)


@pytest.mark.req("EXP-6")
def test_moving_a_file_changes_the_fingerprints(package: Path) -> None:
    """A file's path counts, not only its contents."""
    before = both(package)
    (package / "sim/run.py").rename(package / "sim/start.py")
    after = both(package)
    assert after[0] != before[0]
    assert after[1] != before[1]


@pytest.mark.req("EXP-6")
def test_a_contact_model_without_its_module_is_an_error(package: Path) -> None:
    """Its code can't be fingerprinted, or run."""
    message = "sim/contact_models/ has no module for 'dem': dem.py"
    with pytest.raises(LookupError, match=message):
        run_fingerprint("dem", COMPRESSION, package)


# What counts of a test plugin: APP-37 and decision 0031.


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """Return a copy of forge's compression, for a test to change."""
    return copy_compression(tmp_path / "project")


def edit(path: Path, old: str, new: str) -> None:
    """Replace text that a file has once."""
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    path.write_text(text.replace(old, new), encoding="utf-8")


Change = tuple[str, str, str]
"""A file of the plugin, and the text in it to replace."""

NOTE: Change = ("loading.py", "SPAN = 3.0", "SPAN = 4.0")
SCRIPT: Change = ("results.py", "MODULUS_LOW = 0.15", "MODULUS_LOW = 0.2")
MEASURE: Change = ("test.toml", "[measures.axial_strain]", "[measures.strain]")
RESULT: Change = ("test.toml", "[results.peak_stress]", "[results.peak]")
LIMIT: Change = ("test.toml", "default = 100", "default = 50")
WORDS: Change = ("test.toml", 'label = "Axial strain"', 'label = "Strain"')


@pytest.mark.req("APP-37", "EXP-6", "EXP-7", "DATA-7", "PAPER-8")
@pytest.mark.parametrize(
    ("change", "stale"),
    [
        (NOTE, {"run"}),
        (SCRIPT, {"results", "exhibits"}),
        (MEASURE, {"run", "exhibits"}),
        (RESULT, {"results", "exhibits"}),
        (LIMIT, {"exhibits"}),
        (WORDS, {"exhibits"}),
    ],
    ids=["loading.py", "results.py", "a measure", "a result", "a default", "a label"],
)
def test_a_change_to_a_plugin_reaches_what_it_can_change(
    folder: Path, tmp_path: Path, change: Change, stale: set[str]
) -> None:
    """The simulations only through `loading.py`, and through the measures' names."""
    paper = tmp_path / "exhibits.py"
    write(paper, "# a paper's exhibits\n")

    def fingerprints() -> dict[str, str]:
        kind = read_kind(folder, "a-test")
        return {
            "run": run_fingerprint("cpm", kind),
            "results": analysis_fingerprint(kind),
            "exhibits": exhibits_fingerprint(paper, "elsevier", [kind]),
        }

    before = fingerprints()
    name, old, new = change
    if change == MEASURE:
        edit(folder / name, 'measure = "axial_strain"', 'measure = "strain"')
    edit(folder / name, old, new)
    after = fingerprints()
    assert {part for part, found in after.items() if found != before[part]} == stale


@pytest.mark.req("APP-37", "EXP-6")
def test_the_measures_order_counts_for_a_run(folder: Path) -> None:
    """It's the order of the columns in `series.csv`."""
    before = read_kind(folder, "a-test")
    text = (folder / "test.toml").read_text(encoding="utf-8")
    start, middle, end = (
        text.index(f"[{table}]")
        for table in ("measures.axial_strain", "measures.axial_stress", "curve.x")
    )
    swapped = text[middle:end] + text[start:middle]
    (folder / "test.toml").write_text(text[:start] + swapped + text[end:])
    after = read_kind(folder, "a-test")
    assert list(after.about.measures) == ["axial_stress", "axial_strain"]
    assert run_fingerprint("cpm", after) != run_fingerprint("cpm", before)


@pytest.mark.req("APP-37", "EXP-6")
def test_a_plugin_counts_the_same_wherever_its_folder_is(folder: Path) -> None:
    """So a run's ID doesn't depend on where a user keeps their tests."""
    copy = read_kind(folder, "a-test")
    assert run_fingerprint("cpm", copy) == run_fingerprint("cpm", COMPRESSION)
    assert analysis_fingerprint(copy) == analysis_fingerprint(COMPRESSION)


@pytest.mark.req("EXP-6", "EXP-8")
def test_the_real_package_has_both_fingerprints() -> None:
    """CPM and uniaxial compression, the only ones so far."""
    run = run_fingerprint("cpm", COMPRESSION)
    packing = packing_fingerprint()
    assert run != packing
    assert run == run_fingerprint("cpm", COMPRESSION)


@pytest.mark.req("EXP-6")
def test_the_real_simulation_code_counts_its_schemas_and_no_others() -> None:
    """Its run directories' schemas count; results, data stores and plugins don't.

    So a change to what `test.toml` may hold makes no run stale (EXP-7).
    """
    schemas = {name for name in run_files("cpm") if "schemas/" in name}
    assert {"schemas/catalog.py", "schemas/run_directory.py"} <= schemas
    others = {"schemas/results.py", "schemas/data_store.py", "schemas/plugins.py"}
    assert not others & schemas


# The analysis code's fingerprint: DATA-7 and decision 0013.


@pytest.mark.req("DATA-7")
def test_the_analysis_fingerprint_covers_analysis_and_the_results_schema(
    package: Path,
) -> None:
    """But not files Python or file browsers write."""
    write(package / "analysis/__pycache__/results.cpython-314.pyc", "bytecode")
    write(package / "analysis/.DS_Store", "a file browser's")
    assert analysis_files(package) == [
        "analysis/__init__.py",
        "analysis/results.py",
        "schemas/results.py",
    ]


@pytest.mark.req("DATA-7")
@pytest.mark.parametrize(
    ("name", "counts"),
    [
        ("analysis/results.py", True),
        ("schemas/results.py", True),
        ("schemas/base.py", False),
        ("sim/run.py", False),
        ("cli.py", False),
    ],
)
def test_only_analysis_and_the_results_schema_change_it(
    package: Path, name: str, *, counts: bool
) -> None:
    """So results get a new ID when how they're computed or written changes."""
    before = analysis_fingerprint(COMPRESSION, package)
    write(package / name, (package / name).read_text() + "# changed\n")
    assert (analysis_fingerprint(COMPRESSION, package) != before) == counts


@pytest.mark.req("DATA-7")
def test_the_real_analysis_fingerprint_counts_analysis_and_results() -> None:
    """And nothing of the simulation code or the store."""
    files = analysis_files()
    assert {"analysis/results.py", "schemas/results.py"} <= set(files)
    assert all(
        name.startswith("analysis/") or name == "schemas/results.py" for name in files
    )


# The exhibit code: REPRO-8 and PAPER-8.


@pytest.mark.req("REPRO-8", "PAPER-8")
def test_the_exhibits_fingerprint_covers_the_builders_and_the_papers_style(
    package: Path,
) -> None:
    """With the analysis code, and without other journals' styles."""
    assert exhibits_files("one", package) == [
        "analysis/__init__.py",
        "analysis/results.py",
        "exhibits/__init__.py",
        "exhibits/builders.py",
        "exhibits/styles/one.mplstyle",
        "schemas/results.py",
    ]


@pytest.mark.req("REPRO-8", "PAPER-8")
@pytest.mark.parametrize(
    ("name", "counts"),
    [
        ("exhibits/builders.py", True),
        ("exhibits/styles/one.mplstyle", True),
        ("exhibits/styles/other.mplstyle", False),
        ("analysis/results.py", True),
        ("schemas/results.py", True),
        ("sim/run.py", False),
        ("cli.py", False),
    ],
)
def test_only_the_code_that_builds_exhibits_changes_it(
    package: Path, tmp_path: Path, name: str, *, counts: bool
) -> None:
    """So `forge paper check` finds the exhibits that older code built."""
    script = tmp_path / "exhibits.py"
    write(script, "# a paper's exhibits\n")
    before = exhibits_fingerprint(script, "one", [], package)
    write(package / name, (package / name).read_text() + "# changed\n")
    assert (exhibits_fingerprint(script, "one", [], package) != before) == counts


@pytest.mark.req("REPRO-8", "PAPER-8")
def test_the_papers_script_counts_by_its_contents(
    package: Path, tmp_path: Path
) -> None:
    """Wherever the repo is checked out."""
    first, copy, changed = (tmp_path / n / "exhibits.py" for n in ("a", "b", "c"))
    write(first, "# a paper's exhibits\n")
    write(copy, "# a paper's exhibits\n")
    write(changed, "# a paper's other exhibits\n")
    before = exhibits_fingerprint(first, "one", [], package)
    assert exhibits_fingerprint(copy, "one", [], package) == before
    assert exhibits_fingerprint(changed, "one", [], package) != before


@pytest.mark.req("PAPER-3", "PAPER-8")
def test_a_journal_without_a_style_has_no_fingerprint(
    package: Path, tmp_path: Path
) -> None:
    """The error names it."""
    script = tmp_path / "exhibits.py"
    write(script, "")
    with pytest.raises(LookupError, match="no style for the journal 'none'"):
        exhibits_fingerprint(script, "none", [], package)
