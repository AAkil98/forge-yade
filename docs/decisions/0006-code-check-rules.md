# 0006. Code-check rules: which are off, and why

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-18
- **Changes:** none in the spec; records the rules QUAL-6 lets a decision
  turn off

## Context

QUAL-6 requires code checks on every commit, and a decision record for each
rule turned off or file excluded. `pyproject.toml` turns on every Ruff rule
(`select = ["ALL"]`) and mypy's strict mode. A few Ruff rules contradict
each other or the formatter, and one doesn't fit tests.

## Decision

These rules are off, and no others:

| Rule | Where | Why |
|---|---|---|
| D203 | everywhere | contradicts D211 (no blank line before a class docstring); Ruff needs one of the pair |
| D213 | everywhere | contradicts D212 (the summary starts on the docstring's first line); same |
| COM812 | everywhere | conflicts with Ruff's formatter, which places trailing commas itself |
| ISC001 | everywhere | conflicts with Ruff's formatter, which may join strings on one line |
| T201 | everywhere | forbids `print`, but the tools are command-line programs whose output is printed |
| S101 | `tests/**` | forbids `assert`, which is how pytest checks results |

Two settings fix findings instead of silencing them:

- **Copyright notices (CPY001):** every source file starts with
  `SPDX-License-Identifier: MIT`, and Ruff is set to recognize that line as
  the notice.
- **Python versions:** code targets Python 3.14, the image's. But
  `tools/check_spec.py` runs on the host's Python (`CLAUDE.md`), so Ruff
  checks it as Python 3.9 (`per-file-target-version`). Without that, the
  formatter rewrote `except (A, B):` to the 3.14-only `except A, B:`.

## Alternatives considered

- **Ruff's default rules only:** fewer findings, but it leaves out the
  docstring, typing, security and complexity rules that catch real
  mistakes.
- **Turn S101 off everywhere:** `assert` in code is dropped when Python runs
  with `-O`, so it must not guard anything outside tests.
- **Run the spec checker in the image, so it can be Python 3.14:** the
  session ceremony runs it on the host, which needs only git and a
  container runtime (ENV-6). Python 3.9 keeps it runnable on any host that
  has Python.

## Consequences

- A new finding is fixed in the code; turning off another rule needs a new
  record.
- `check_spec.py`'s master copy (in the project lead's knowledge base)
  should take the same refactoring, or the two copies drift. That's a
  proposal for the knowledge base, not part of this repo.
