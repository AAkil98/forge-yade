# SPDX-License-Identifier: MIT
r"""Numbers with units typed into a manuscript, which may be copied results (PAPER-8).

A result reaches a manuscript only as a macro (PAPER-2), so any other number
with a unit is reported, unless `paper.toml` allows it. Found are:

- siunitx quantities, such as `\qty{50}{\milli\metre}` or `\ang{30}`;
- a number and a unit's symbol or name, however they're joined: `50 mm`,
  `50~mm`, `$7.1\,\mathrm{MPa}$`, `0.1/s`, `4\%`, `30$^\circ$`.

Left out are comments, TeX's own lengths (`pt`, `em`, `ex`), and the arguments
of commands that lay out the page or name something, such as
`\includegraphics[width=80mm]{…}`, `\vspace{3mm}` and `\ref{…}`: no reader
sees those. Better to report a number that isn't a result, which costs a line
in `paper.toml`, than to miss one that is.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

_HIDDEN = "\0"
"""Stands for each character that isn't searched. It's no space, so a number
before hidden text and a unit after it don't join."""

_COMMENT = re.compile(r"(?<!\\)(?:\\\\)*(%[^\n]*)")

_GROUP = r"\{(?:[^{}]|\{[^{}]*\})*\}"
_OPTION = r"\[[^\]]*\]"

_UNSEEN = re.compile(
    "|".join(
        (
            # Options, then a file, a package, or what is resized.
            rf"\\(?:includegraphics|usepackage|RequirePackage|documentclass)\*?\s*(?:{_OPTION}\s*)*{_GROUP}",
            # Spaces, lengths and rules.
            rf"\\(?:vspace|hspace|vskip|hskip|geometry)\*?\s*(?:{_GROUP})?",
            rf"\\(?:setlength|addtolength)\s*(?:{_GROUP}|\\[A-Za-z]+)\s*{_GROUP}",
            rf"\\rule\s*(?:{_OPTION})?\s*{_GROUP}\s*{_GROUP}",
            rf"\\(?:parbox|resizebox)\*?\s*(?:{_OPTION}\s*)*{_GROUP}",
            rf"\\begin\s*\{{(?:minipage|tabular[x*]?|array)\*?\}}\s*(?:{_OPTION}\s*)*{_GROUP}",
            rf"\\\\\*?\s*{_OPTION}",
            # Names, files and addresses.
            rf"\\(?:label|input|include|url|href|bibitem|bibliography|(?:[Cc]|auto|eq|page)?ref|cite[a-z]*)\*?\s*(?:{_OPTION}\s*)*{_GROUP}",
        )
    )
)

_NUMBER = (
    r"(?<![A-Za-z0-9_.,\\])[-+\u2212]?\d+(?:(?:[.,]|\{,\}|\\,)\d+)*"
    r"(?:[eE][-+]?\d+)?"
    r"(?:\s*(?:\\times|\\cdot|\u00d7)\s*10\s*\^\s*(?:\{[^{}]*\}|\d))?"
)
_GAP = r"(?:\s|~|\\[,;:!> ]|\\(?:text|textrm|textup|mathrm|rm|thinspace)\b|[{}$-])*"
_SYMBOL = (
    r"(?:(?:[kMGmcdnuµμ]|\\mu\s*)?(?:Pa|Hz|m|N|g|s|J|W|K|L)|min|h|t|°C?)(?![A-Za-z])"
)
_NAME = (
    r"(?:kilo|mega|giga|centi|milli|micro|nano)?"
    r"(?:pascal|met(?:re|er)|newton|gram|second|joule|watt|hertz|kelvin)s?"
    r"|minutes?|hours?|degrees?|tonn?es?|per\s?cent"
)

_TYPED = re.compile(
    rf"\\(?:qty|SI)(?:range|list|product)?\s*(?:{_OPTION})?\s*{_GROUP}\s*{_GROUP}(?:\s*{_GROUP})?"
    rf"|\\ang\s*(?:{_OPTION})?\s*{_GROUP}"
    rf"|{_NUMBER}{_GAP}(?:/{_GAP})?"
    rf"(?:{_SYMBOL}|(?:{_NAME})(?![A-Za-z])|\\%|\\(?:unit|si)\s*(?:{_OPTION})?\s*{_GROUP}"
    r"|\^\s*\{?\s*\\circ|\\(?:degree|textdegree|celsius))"
)


@dataclass(frozen=True)
class Typed:
    """A number with a unit, as a manuscript types it."""

    line: int
    """Its line, counted from 1."""

    text: str
    """The number and its unit, on one line."""


def typed_numbers(text: str, allowed: Iterable[str] = ()) -> list[Typed]:
    """Return the numbers with units in a LaTeX text, but those allowed."""
    searched = _COMMENT.sub(_hide_group, text)
    for entry in allowed:
        searched = _written(entry).sub(_hide, searched)
    searched = _UNSEEN.sub(_hide, searched)
    return [
        Typed(
            line=searched.count("\n", 0, match.start()) + 1,
            text=" ".join(match[0].split()),
        )
        for match in _TYPED.finditer(searched)
        if re.search(r"\d", match[0])
    ]


def is_typed(text: str, entry: str) -> bool:
    """Return whether a LaTeX text has an allowed number, outside its comments."""
    return _written(entry).search(_COMMENT.sub(_hide_group, text)) is not None


def _written(entry: str) -> re.Pattern[str]:
    """Return a pattern for an allowed number, whatever spaces it's written with.

    It matches the whole number only: `0 mm` isn't found in `50 mm`.
    """
    words = [re.escape(word) for word in re.split(r"[\s~]+", entry.strip())]
    return re.compile(r"(?<![0-9.,])" + r"[\s~]+".join(words) + r"(?![0-9A-Za-z])")


def _hide(match: re.Match[str]) -> str:
    return re.sub(r"[^\n]", _HIDDEN, match[0])


def _hide_group(match: re.Match[str]) -> str:
    before = match.start(1) - match.start()
    return match[0][:before] + _HIDDEN * len(match[1])
