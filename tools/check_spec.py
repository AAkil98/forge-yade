#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check a project's Markdown specifications for consistency.

Usage: check_spec.py SPEC.md [SPEC.md ...] [--max-width 80]
                     [--exempt RISK ...] [--tests PATH ...] [--report]

Errors (exit status 1):
  - a requirement with no RFC 2119 keyword (MUST, SHOULD or MAY);
  - an ID defined twice;
  - a reference to an undefined ID whose prefix is in use (e.g. EXP-13);
  - a section reference (§14, §3.9) to a heading that doesn't exist;
  - a prose line longer than --max-width (code blocks, tables, URLs exempt);
  - if the spec has a verification table: a requirement missing from it or
    listed twice, a row naming something that isn't a requirement, an empty
    cell, or a method other than T, I, A or "D: <milestone>";
  - with --tests: a citation of an ID that isn't a requirement.

Several specs are checked together: an ID is defined in one of them, once, and
the others and the tests can refer to it. Section references, numbering and
verification tables stay each spec's own.

Warnings (exit status 0): number gaps or out-of-order numbers within a prefix,
sections still marked _TBD, and (with --tests) requirements verified by test
that no file cites.

A requirement is a line starting with "- **ID:**" or "**ID:**", where ID is an
upper-case prefix, a dash and a number (EXP-6). Its text runs on through
indented lines (nested bullets, Choice paragraphs) and, for a paragraph,
through its unindented continuation lines. IDs with an exempt prefix (default
RISK) count as defined but need no keyword.

A verification table is a Markdown table whose header starts with a
"Requirement" column and has a "Method" column. Each row lists one or more
requirement IDs, separated by commas, and its methods: T (test), I
(inspection), A (analysis) or "D: <milestone>" (demonstration).

--tests scans files and folders for citations: req("EXP-6", ...) in code, or
"req: EXP-6, EXP-7" in comments. --report prints each requirement with its
methods and the files that cite it.

Standard library only; Python 3.9+.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

START = re.compile(r"^(?:- )?\*\*([A-Z][A-Z0-9]*-\d+)\b")
KEYWORD = re.compile(r"\b(?:MUST|SHOULD|MAY)\b")
ID_REF = re.compile(r"\b([A-Z][A-Z0-9]*)-(\d+)\b")
ID_ONLY = re.compile(r"^[A-Z][A-Z0-9]*-\d+$")
SECTION_REF = re.compile(r"§(\d+(?:\.\d+)*)")
HEADING = re.compile(r"^#{2,6} (\d+(?:\.\d+)*)[.\s]")
ENDS_REQUIREMENT = re.compile(r"^(?:#|\||- |\* |\d+\. )")
METHOD = re.compile(r"^(?:T|I|A|D: ?\S.*)$")
CITATION = re.compile(r"\breq\s*(?:\(([^)]*)\)|:\s*(.*))")


def prose_lines(lines: list[str]) -> list[tuple[int, str]]:
    """Return (line number, text) for every line outside fenced code blocks."""
    out, in_code = [], False
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("```"):
            in_code = not in_code
            continue
        if not in_code:
            out.append((number, line))
    return out


def requirements(lines: list[tuple[int, str]]) -> list[tuple[str, int, str]]:
    """Return (ID, line number, full text) for every requirement."""
    found: list[tuple[str, int, list[str]]] = []
    parts: list[str] | None = None
    after_blank = False
    for number, line in lines:
        match = START.match(line)
        if match:
            parts = [line]
            found.append((match.group(1), number, parts))
            after_blank = False
        elif parts is not None:
            if not line.strip():
                after_blank = True
                continue
            indented = line.startswith((" ", "\t"))
            if ENDS_REQUIREMENT.match(line) or (after_blank and not indented):
                parts = None
            else:
                parts.append(line.strip())
            after_blank = False
    return [(rid, number, " ".join(parts)) for rid, number, parts in found]


def cells(line: str) -> list[str]:
    """Return the stripped cells of a Markdown table row."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def verification_rows(
    lines: list[tuple[int, str]],
) -> list[tuple[int, list[str], list[str], list[str]]]:
    """Return (line number, IDs, methods, all cells) for each verification row."""
    rows = []
    method_column = None
    for number, line in lines:
        if not line.startswith("|"):
            method_column = None
            continue
        row = cells(line)
        if method_column is None:
            names = [cell.lower() for cell in row]
            if names[0] in ("requirement", "requirements") and "method" in names:
                method_column = names.index("method")
            continue
        if set(line.replace("|", "").strip()) <= set("-: "):
            continue  # the separator row under the header
        ids = [part.strip() for part in row[0].split(",")]
        methods = [part.strip() for part in row[method_column].split(",")]
        rows.append((number, ids, methods, row))
    return rows


def citations(paths: list[Path]) -> tuple[dict[str, set[str]], list[str]]:
    """Return {ID: files citing it} and (location, ID) for every citation."""
    cited: dict[str, set[str]] = defaultdict(set)
    located: list[str] = []
    files = []
    for path in paths:
        if path.is_dir():
            files += [f for f in sorted(path.rglob("*")) if f.is_file()]
        else:
            files.append(path)
    for file in files:
        if "__pycache__" in file.parts:
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for m in CITATION.finditer(line):
                for ref in ID_REF.finditer(m.group(1) or m.group(2) or ""):
                    rid = f"{ref.group(1)}-{ref.group(2)}"
                    cited[rid].add(str(file))
                    located.append(f"{file}:{number}\t{rid}")
    return cited, located


@dataclass
class Findings:
    """Errors and warnings about one spec file, in the order found."""

    path: Path | None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, number: int, message: str) -> None:
        """Record an error at a line of the spec."""
        self.errors.append(f"{self.path}:{number}: {message}")

    def warning(self, number: int, message: str) -> None:
        """Record a warning at a line of the spec."""
        self.warnings.append(f"{self.path}:{number}: {message}")


def check_definitions(
    reqs: list[tuple[str, int, str]],
    exempt: set[str],
    first_seen: dict[str, tuple[Path | None, int]],
    found: Findings,
) -> dict[str, list[int]]:
    """Check for repeated IDs and missing keywords.

    Add where each ID is first defined to `first_seen`, which the specs share,
    and return the numbers seen per prefix.
    """
    numbers: dict[str, list[int]] = defaultdict(list)
    for rid, number, text in reqs:
        prefix, n = rid.rsplit("-", 1)
        numbers[prefix].append(int(n))
        if rid in first_seen:
            path, line = first_seen[rid]
            where = "" if path == found.path else f" of {path}"
            found.error(number, f"{rid} is already defined on line {line}{where}")
        else:
            first_seen[rid] = (found.path, number)
        if prefix not in exempt and not KEYWORD.search(text):
            found.error(number, f"{rid} has no MUST, SHOULD or MAY")
    return numbers


def check_lines(
    lines: list[tuple[int, str]],
    defined: set[str],
    max_width: int,
    found: Findings,
) -> None:
    """Check references, section links, line widths and TBD markers."""
    headings = {m.group(1) for _, line in lines if (m := HEADING.match(line))}
    prefixes = {rid.rsplit("-", 1)[0] for rid in defined}
    for number, line in lines:
        for m in ID_REF.finditer(line):
            rid = f"{m.group(1)}-{m.group(2)}"
            if m.group(1) in prefixes and rid not in defined:
                found.error(number, f"{rid} is referenced but never defined")
        for m in SECTION_REF.finditer(line):
            if m.group(1) not in headings:
                found.error(number, f"§{m.group(1)} has no matching heading")
        if len(line) > max_width and not line.startswith("|") and "://" not in line:
            found.error(number, f"line is {len(line)} characters (max {max_width})")
        if line.startswith("_TBD"):
            found.warning(number, "section still TBD")


def check_numbering(numbers: dict[str, list[int]], found: Findings) -> None:
    """Warn about numbers out of order or missing within each prefix."""
    for prefix, seen in numbers.items():
        if seen != sorted(seen):
            found.warnings.append(
                f"{found.path}: {prefix} numbers are out of order: {seen}"
            )
        missing = sorted(set(range(1, max(seen) + 1)) - set(seen))
        if missing:
            found.warnings.append(f"{found.path}: {prefix} numbers missing: {missing}")


def check_row(
    row: tuple[int, list[str], list[str], list[str]],
    required: set[str],
    methods_of: dict[str, list[str]],
    found: Findings,
) -> None:
    """Check one verification row, and record its requirements' methods."""
    number, ids, methods, cells_ = row
    if any(not cell for cell in cells_):
        found.error(number, "verification row has an empty cell")
    for rid in ids:
        if not ID_ONLY.match(rid) or rid not in required:
            found.error(
                number, f"{rid!r} in the verification table is not a requirement"
            )
        elif rid in methods_of:
            found.error(number, f"{rid} is listed twice in the verification table")
        else:
            methods_of[rid] = methods
    for method in methods:
        if not METHOD.match(method):
            found.error(number, f"unknown verification method {method!r}")


def check_verification(
    lines: list[tuple[int, str]],
    reqs: list[tuple[str, int, str]],
    required: set[str],
    found: Findings,
) -> tuple[dict[str, list[str]], bool]:
    """Check the verification table, if the spec has one.

    Return each requirement's methods, and whether the table exists.
    """
    methods_of: dict[str, list[str]] = {}
    rows = verification_rows(lines)
    for row in rows:
        check_row(row, required, methods_of, found)
    if rows:
        for rid, number, _ in reqs:
            if rid in required and rid not in methods_of:
                found.error(number, f"{rid} is missing from the verification table")
    return methods_of, bool(rows)


def check_citations(
    tests: list[Path],
    counted: list[str],
    methods_of: dict[str, list[str]],
    found: Findings,
) -> dict[str, set[str]]:
    """Check that tests cite only requirements, and find untested ones.

    Return the files that cite each requirement.
    """
    required = set(counted)
    cited, located = citations(tests)
    for entry in located:
        where, rid = entry.split("\t")
        if rid not in required:
            found.errors.append(f"{where}: cites {rid}, which isn't a requirement")
    untested = [
        rid for rid in counted if "T" in methods_of.get(rid, []) and rid not in cited
    ]
    if untested:
        found.warnings.append(
            f"{len(untested)} requirements verified by test are cited by no "
            f"test: {', '.join(untested)}"
        )
    return cited


def print_report(
    counted: list[str], methods_of: dict[str, list[str]], cited: dict[str, set[str]]
) -> None:
    """Print each requirement with its methods and the files that cite it."""
    print("\n| Requirement | Method | Cited by |\n|---|---|---|")
    for rid in counted:
        files = ", ".join(sorted(cited.get(rid, ()))) or "none"
        print(f"| {rid} | {', '.join(methods_of.get(rid, ['none']))} | {files} |")
    print()


def check(
    paths: list[Path],
    max_width: int,
    exempt: set[str],
    tests: list[Path] | None,
    *,
    show_report: bool,
) -> int:
    """Check the specs, print the findings, and return the exit status."""
    specs = []
    first_seen: dict[str, tuple[Path | None, int]] = {}
    for path in paths:
        lines = prose_lines(path.read_text(encoding="utf-8").splitlines())
        found = Findings(path)
        reqs = requirements(lines)
        numbers = check_definitions(reqs, exempt, first_seen, found)
        specs.append((lines, reqs, numbers, found))

    counted: list[str] = []
    methods_of: dict[str, list[str]] = {}
    has_table = False
    for lines, reqs, numbers, found in specs:
        check_lines(lines, set(first_seen), max_width, found)
        check_numbering(numbers, found)
        own = [rid for rid, _, _ in reqs if rid.rsplit("-", 1)[0] not in exempt]
        methods, table = check_verification(lines, reqs, set(own), found)
        counted += own
        methods_of.update(methods)
        has_table = has_table or table

    of_tests = Findings(None)
    cited: dict[str, set[str]] = {}
    if tests is not None:
        cited = check_citations(tests, counted, methods_of, of_tests)

    findings = [*(found for *_, found in specs), of_tests]
    errors = [message for found in findings for message in found.errors]
    warnings = [message for found in findings for message in found.warnings]
    for message in errors + warnings:
        print(message)
    if show_report:
        print_report(counted, methods_of, cited)
    ids = sum(len(reqs) for _, reqs, _, _ in specs)
    summary = (
        f"{len(counted)} requirements, {ids - len(counted)} exempt IDs; "
        f"{len(errors)} errors, {len(warnings)} warnings"
    )
    if has_table:
        summary += f"; {len(methods_of)} with a verification method"
    print(summary)
    return 1 if errors else 0


def main() -> int:
    """Parse the command line and check the specs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "specs",
        nargs="+",
        type=Path,
        metavar="spec",
        help="a specification's Markdown file",
    )
    parser.add_argument("--max-width", type=int, default=80, help="longest prose line")
    parser.add_argument(
        "--exempt",
        nargs="*",
        default=["RISK"],
        help="ID prefixes that need no keyword (default: RISK)",
    )
    parser.add_argument(
        "--tests",
        nargs="+",
        type=Path,
        help="files or folders to scan for citations of requirements",
    )
    parser.add_argument(
        "--report",
        action="store_true",
        help="print each requirement with its methods and citing files",
    )
    args = parser.parse_args()
    return check(
        args.specs,
        args.max_width,
        set(args.exempt),
        args.tests,
        show_report=args.report,
    )


if __name__ == "__main__":
    sys.exit(main())
