# SPDX-License-Identifier: MIT
r"""The builders of standard exhibits, which papers share (PAPER-1, PAPER-2).

A paper's `exhibits.py` defines `build(exhibits)`, which calls them:

    def build(exhibits: Exhibits) -> None:
        exhibits.curves("stress-strain", "a-study", {"base": "AAC 500"})
        exhibits.value("peakStress", "a-study", "base", "peak_stress", "MPa")

They read runs and results only through the store's readers, one pair per
exhibit, so each exhibit records exactly what it was built from (REPRO-8).
Only committed code counts: an exhibit whose runs or results came from
uncommitted changes is refused (REPRO-9). One built from a material that
hasn't been accepted says so: a figure in a note under it, a value with a
dagger (PAPER-7).

Sizes, fonts and colors all come from the journal's style file (PAPER-3).
"""

from __future__ import annotations

import csv
import io
import warnings
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

import matplotlib as mpl
from matplotlib import style
from matplotlib.figure import Figure
from pydantic import ValidationError

from forge_yade.schemas.paper import Exhibit, Read
from forge_yade.schemas.results import STATISTICS_FILE
from forge_yade.schemas.run_directory import SERIES_FILE
from forge_yade.store.directories import RESULTS
from forge_yade.store.readers import ResultsReader, RunReader

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from pathlib import Path

    from forge_yade.schemas.paper import Kind
    from forge_yade.schemas.plugins import Axis, KindOfTest, Plugin
    from forge_yade.schemas.results import ResultsProvenance, ResultsVariation

NOT_ACCEPTED = frozenset({"literature"})
"""The origins of a material's values that no one has accepted (CAL-4). Every
origin so far is one: accepted materials come with calibration."""

NOTE = "Uncalibrated material: values from the literature"
"""What a figure says when a material behind it hasn't been accepted (PAPER-7)."""

DAGGER = r"\textsuperscript{\textdagger}"
"""What a value ends with then: the manuscript says what it means (PAPER-7)."""

PERCENT = 1e-2
MEGAPASCAL = 1e6

FEWEST = 2
"""The fewest runs that have a scatter."""

DIGITS = 2
"""The significant digits a scatter is written with; its mean gets as many
decimals."""


class ExhibitError(Exception):
    """An exhibit that can't be built; the message names it and says why."""


@dataclass(frozen=True)
class Unit:
    """A unit that values are written in."""

    size: float
    """Its size, in the metric's own unit."""

    of: str
    """The metric's own unit, as its schema declares it."""

    latex: str
    """The unit as siunitx writes it."""


UNITS = {
    "MPa": Unit(MEGAPASCAL, "Pa", r"\mega\pascal"),
    "GPa": Unit(1e9, "Pa", r"\giga\pascal"),
    "%": Unit(PERCENT, "1", r"\percent"),
}
"""The units a value may be written in."""

UnitName = Literal["MPa", "GPa", "%"]


@dataclass(frozen=True)
class Cited:
    """A study that a paper cites, as its exhibits need it."""

    results_id: str
    """The ID of the results to use."""

    kind: KindOfTest
    """Its kind of test, which says how its curve is drawn."""


class Exhibits:
    """A paper's exhibits, as its `exhibits.py` builds them one by one."""

    def __init__(self, store: Path, cited: Mapping[str, Cited], journal: Path) -> None:
        """Build from `store`, a folder already checked to be a data store.

        `cited` gives the studies that the paper cites, by name, and
        `journal` is the journal's style file.
        """
        self._store = store
        self._cited = cited
        self._journal = journal
        self.built: list[Exhibit] = []
        """Each exhibit, with what it was built from, in the script's order."""
        self.files: dict[str, bytes] = {}
        """The files of the figures, by name."""
        self.macros: list[str] = []
        """The LaTeX macro of each value."""

    def curves(self, name: str, study: str, variations: Mapping[str, str]) -> None:
        """Draw a study's curves: a line per replicate, a color per variation.

        `variations` gives the variations to draw, in order, by their names
        in the study, each with what the legend calls it. One variation
        needs no legend.
        """
        reader = ResultsReader(self._store)
        record = self._record(name, study, reader)
        found = [_variation(name, record, variation) for variation in variations]
        uncalibrated = self._uncalibrated(name, [r for v in found for r in _ids(v)])
        runs = RunReader(self._store)
        about = self._cited[study].kind.about
        axes = [_axis(about, axis) for axis in (about.curve.x, about.curve.y)]
        lines = [
            [_curve(runs.output(run, SERIES_FILE), axes) for run in _ids(variation)]
            for variation in found
        ]
        with style.context(self._journal, after_reset=True):
            colors = len(mpl.rcParams["axes.prop_cycle"])
            if not 1 <= len(found) <= colors:
                message = (
                    f"{name}: {len(found)} variations to draw, and the journal's"
                    f" style has {colors} colors that readers can tell apart"
                )
                raise ExhibitError(message)
            figure = _draw(lines, list(variations.values()), axes)
            if uncalibrated:
                figure.supxlabel(NOTE)
            try:
                # Without a creation date, the same curves give the same bytes.
                pdf = _saved(figure, "pdf", {"CreationDate": None})
                png = _saved(figure, "png", {})
            except UserWarning as warning:
                message = f"{name}: {warning}"
                raise ExhibitError(message) from warning
        self.files |= {f"{name}.pdf": pdf, f"{name}.png": png}
        self._add(name, "figure", Read(runs=runs.read))

    def value(
        self, name: str, study: str, variation: str, metric: str, unit: UnitName
    ) -> None:
        r"""Write a metric's mean over a variation's replicates as a macro, `\<name>`.

        It prints the mean, its scatter (the sample standard deviation), the
        unit and the number of replicates, so none is quoted without the
        others. The scatter sets the precision: two significant digits, or
        whole units if it's larger.
        """
        reader = ResultsReader(self._store)
        record = self._record(name, study, reader)
        uncalibrated = self._uncalibrated(
            name, _ids(_variation(name, record, variation))
        )
        written = UNITS[unit]
        units = {n: r.unit for n, r in self._cited[study].kind.about.results.items()}
        if units.get(metric) != written.of:
            known = ", ".join(f"{m} ({u})" for m, u in units.items())
            message = f"{name}: no metric {metric!r} to write in {unit}, only {known}"
            raise ExhibitError(message)
        data = reader.output(study, record.results_id, STATISTICS_FILE)
        row = next(r for r in _rows(data) if r["variation"] == variation)
        runs = int(row["runs"])
        if runs < FEWEST:
            message = f"{name}: {variation!r} has {runs} complete run(s), so no scatter"
            raise ExhibitError(message)
        spread = float(row[f"{metric}_std"]) / written.size
        if spread <= 0:
            message = f"{name}: {variation!r}'s runs all have the same {metric}"
            raise ExhibitError(message)
        mean, scatter = _rounded(float(row[f"{metric}_mean"]) / written.size, spread)
        options = "uncertainty-mode=separate, separate-uncertainty-units=single"
        quantity = rf"\qty[{options}]{{{mean} \pm {scatter}}}{{{written.latex}}}"
        mark = DAGGER if uncalibrated else ""
        self.macros.append(
            rf"\newcommand{{\{name}}}{{{quantity} ($n = {runs}$){mark}}}"
        )
        self._add(name, "value", Read(results=reader.read))

    def _add(self, name: str, kind: Kind, read: Read) -> None:
        """Record an exhibit, if its name is one its kind may have."""
        try:
            self.built.append(Exhibit(name=name, kind=kind, read=read))
        except ValidationError as error:
            message = f"{name}: {error.errors()[0]['msg']}"
            raise ExhibitError(message) from error

    def _record(
        self, name: str, study: str, reader: ResultsReader
    ) -> ResultsProvenance:
        """Return the record of a study's results, computed by committed code."""
        if any(exhibit.name == name for exhibit in self.built):
            message = f"{name}: the paper has two exhibits with this name"
            raise ExhibitError(message)
        cited = self._cited.get(study)
        if cited is None:
            message = f"{name}: paper.toml doesn't list the study {study!r}"
            raise ExhibitError(message)
        record = reader.record(study, cited.results_id)
        if record.code.uncommitted:
            message = (
                f"{name}: {study}'s results were computed with uncommitted"
                " changes, so no exhibit may use them (REPRO-9). To have them"
                f" computed again, remove {RESULTS}/{study}/{cited.results_id} from the"
                " data store"
            )
            raise ExhibitError(message)
        return record

    def _uncalibrated(self, name: str, runs: Iterable[str]) -> bool:
        """Return whether any run's material hasn't been accepted (CAL-4).

        A run of uncommitted code is refused (REPRO-9).
        """
        reader = RunReader(self._store)
        records = [reader.record(run) for run in runs]
        for record in records:
            if record.code.uncommitted:
                message = (
                    f"{name}: run {record.run_id} ran with uncommitted changes, so"
                    " no exhibit may use it (REPRO-9)"
                )
                raise ExhibitError(message)
        return any(r.inputs.description.origin.kind in NOT_ACCEPTED for r in records)


def _variation(
    name: str, record: ResultsProvenance, variation: str
) -> ResultsVariation:
    """Return a variation of the results by its name, if it has complete runs."""
    variations = {v.name: v for v in record.identity.variations}
    if variation not in variations:
        message = (
            f"{name}: {record.identity.study} has no variation {variation!r}, only"
            f" {', '.join(map(repr, variations))}"
        )
        raise ExhibitError(message)
    if not variations[variation].runs:
        message = f"{name}: {variation!r} has no complete runs"
        raise ExhibitError(message)
    return variations[variation]


def _ids(variation: ResultsVariation) -> list[str]:
    return [run.run_id for run in variation.runs]


def _rows(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"))))


@dataclass(frozen=True)
class Drawn:
    """An axis of a test's curve, as it's drawn (APP-9)."""

    column: str
    """The column of `series.csv` it shows."""

    label: str
    """Its label, with the unit."""

    flipped: bool
    """Whether values are drawn with their sign changed."""

    size: float
    """What one of the unit shown is worth, in the column's."""


def _axis(about: Plugin, axis: Axis) -> Drawn:
    """Return how an axis of a test's curve is drawn, as its `test.toml` says."""
    measure = about.measures[axis.measure]
    label = axis.label or measure.label
    if measure.shown != "1":
        label = f"{label} ({measure.shown})"
    return Drawn(axis.measure, label, axis.flipped, measure.size)


Line = list[list[float]]
"""A curve to draw: the values along each axis."""


def _curve(data: bytes, axes: list[Drawn]) -> Line:
    """Return a curve's values along each axis, as they're drawn."""
    rows = _rows(data)
    return [
        [
            (-float(row[axis.column]) if axis.flipped else float(row[axis.column]))
            / axis.size
            for row in rows
        ]
        for axis in axes
    ]


def _draw(groups: list[list[Line]], names: list[str], drawn: list[Drawn]) -> Figure:
    """Draw each group's curves in the style's color of the same position."""
    figure = Figure()
    axes = figure.subplots()
    for index, (group, name) in enumerate(zip(groups, names, strict=True)):
        for position, line in enumerate(group):
            # One legend entry per variation, not per replicate.
            label = name if position == 0 else None
            axes.plot(*line, color=f"C{index}", label=label)
    axes.set_xlabel(drawn[0].label)
    axes.set_ylabel(drawn[1].label)
    axes.set_xlim(left=0)
    axes.set_ylim(bottom=0)
    if len(groups) > 1:
        axes.legend()
    return figure


def _saved(figure: Figure, kind: str, metadata: dict[str, None]) -> bytes:
    """Return the figure as a file's bytes; raise what Matplotlib warns about.

    It only warns that the font has no such character, and leaves it out:
    s⁻¹ would be printed as s ¹.
    """
    data = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("error", UserWarning)
        figure.savefig(data, format=kind, metadata=metadata)
    return data.getvalue()


def _rounded(mean: float, scatter: float) -> tuple[str, str]:
    """Return both with as many decimals as show `DIGITS` digits of the scatter."""
    # The exponent once rounded: 0.0996 is written 0.10, not 0.100.
    exponent = int(f"{scatter:.{DIGITS - 1}e}".partition("e")[2])
    decimals = max(0, DIGITS - 1 - exponent)
    return f"{mean:.{decimals}f}", f"{scatter:.{decimals}f}"
