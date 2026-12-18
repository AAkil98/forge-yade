# SPDX-License-Identifier: MIT
"""Tests of the spec checker, tools/check_spec.py (QUAL-11)."""

import importlib.util
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from types import ModuleType

CHECKER = Path(__file__).parents[2] / "tools" / "check_spec.py"

GOOD_SPEC = """\
# Spec

## 1. Things

- **EXP-1:** It MUST work, as §1 says.
- **EXP-2:** It SHOULD see EXP-1.

| Requirement | Method | How |
|---|---|---|
| EXP-1 | T | unit |
| EXP-2 | I, D: M3 | review |
"""

BAD_SPEC = """\
# Spec

## 1. Things

- **EXP-1:** It MUST work.
- **EXP-1:** Again, it MUST work.
- **EXP-3:** No keyword here.
- **EXP-2:** It SHOULD see EXP-9 and §7.
  - nested MAY line

_TBD: later_

| Requirement | Method | Notes |
|---|---|---|
| EXP-1 | T | ok |
| EXP-1, FOO | X | dup and bad |
| EXP-2 | T, D: M3 | |
"""


def load_checker() -> ModuleType:
    """Import tools/check_spec.py, which isn't in a package."""
    spec = importlib.util.spec_from_file_location("check_spec", CHECKER)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["check_spec"] = module
    spec.loader.exec_module(module)
    return module


def run(tmp_path: Path, spec_text: str, tests: dict[str, str] | None = None) -> int:
    """Check a spec written to a temporary folder; return the exit status."""
    spec = tmp_path / "spec.md"
    spec.write_text(spec_text, encoding="utf-8")
    test_dir = tmp_path / "tests"
    test_dir.mkdir()
    for name, text in (tests or {}).items():
        (test_dir / name).write_text(text, encoding="utf-8")
    status: int = load_checker().check(
        spec, 80, {"RISK"}, [test_dir], show_report=False
    )
    return status


@pytest.mark.req("QUAL-11")
def test_a_consistent_spec_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A spec whose requirements are all defined and verified has no errors."""
    status = run(tmp_path, GOOD_SPEC, {"t.py": '@req("EXP-1")\n'})
    out = capsys.readouterr().out
    assert status == 0
    assert "2 requirements, 0 exempt IDs; 0 errors, 0 warnings" in out


@pytest.mark.req("QUAL-11")
def test_every_kind_of_error_is_found(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Each error the checker documents is reported, at the right line."""
    status = run(tmp_path, BAD_SPEC, {"t.py": "# req: EXP-2, EXP-7\n"})
    out = capsys.readouterr().out
    assert status == 1
    for expected in [
        "spec.md:6: EXP-1 is already defined on line 5",
        "spec.md:7: EXP-3 has no MUST, SHOULD or MAY",
        "spec.md:8: EXP-9 is referenced but never defined",
        "spec.md:8: §7 has no matching heading",
        "spec.md:16: EXP-1 is listed twice in the verification table",
        "spec.md:16: 'FOO' in the verification table is not a requirement",
        "spec.md:16: unknown verification method 'X'",
        "spec.md:17: verification row has an empty cell",
        "spec.md:7: EXP-3 is missing from the verification table",
        "t.py:1: cites EXP-7, which isn't a requirement",
        "spec.md:11: section still TBD",
        "EXP numbers are out of order: [1, 1, 3, 2]",
    ]:
        assert expected in out


@pytest.mark.req("QUAL-11")
def test_untested_requirements_are_listed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A requirement verified by test that no test cites is a warning."""
    status = run(tmp_path, GOOD_SPEC)
    out = capsys.readouterr().out
    assert status == 0
    assert "1 requirements verified by test are cited by no test: EXP-1" in out
