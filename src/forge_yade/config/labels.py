# SPDX-License-Identifier: MIT
"""Labels of variations: what tells one from the others, for people (APP-8).

A variation's name comes from the paths of its values, such as
`material.eps_crack_onset=0.0003` (EXP-3), and stored results use it. Its label
says the same in words: `Cracking strain 0.03 %` (decision 0041).

A test's settings have their labels and units in its `test.toml`. Those of every
other setting are here, and not beside the setting in `schemas/catalog.py`: that's
simulation code, so a word changed there would make every run stale (EXP-6).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING

from forge_yade.schemas.plugins import LOADING, UNITS, Group, Setting

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

    from pydantic import JsonValue

    from forge_yade.config.study import Variation
    from forge_yade.schemas.plugins import KindOfTest

BASE = "Base"
"""The label of the variation that sets nothing of its own."""

LEAST_DIGITS, MOST_DIGITS = 4, 12
"""How many significant digits a number has: as many as the study gives, within
these. In another unit it can need more, and past the most they're noise."""


@dataclass(frozen=True)
class Label:
    """How a setting is shown."""

    label: str
    """Its short name."""

    unit: str = "1"
    """Its SI unit, which its schema declares too (EXP-2)."""

    shown_in: str | None = None
    """The unit it's shown in, if it's another: one of `UNITS`."""

    @property
    def shown(self) -> str:
        """The unit it's shown in."""
        return self.shown_in or self.unit.replace("^3", "³")

    @property
    def size(self) -> float:
        """What one of the unit it's shown in is worth, in its SI unit."""
        return UNITS[self.unit][self.shown_in] if self.shown_in else 1.0


LABELS = {
    "specimen.packing": Label("Packing"),
    "specimen.material": Label("Material"),
    "material.contact_model": Label("Contact model"),
    "material.young": Label("Contact stiffness", "Pa", "GPa"),
    "material.poisson": Label("Shear stiffness ratio"),
    "material.friction_angle": Label("Friction angle", "rad", "deg"),
    "material.sigma_t": Label("Shear cohesion", "Pa", "MPa"),
    "material.eps_crack_onset": Label("Cracking strain", "1", "%"),
    "material.rel_ductility": Label("Ductility"),
    "material.density": Label("Sphere density", "kg/m^3"),
    "material.interaction_radius": Label("Bonding range"),
    "material.origin.kind": Label("Origin"),
    "material.origin.references": Label("References"),
    "packing.shape.kind": Label("Shape"),
    "packing.shape.dimensions": Label("Size", "m", "mm"),
    "packing.particles.radius": Label("Sphere radius", "m", "mm"),
    "packing.particles.relative_spread": Label("Sphere size spread", "1", "%"),
    "packing.method.kind": Label("Packing method"),
    "packing.method.solid_fraction": Label("Solid fraction"),
    "packing.method.start_scale": Label("Starting sphere size", "1", "%"),
    "packing.method.growth_steps": Label("Growth steps"),
    "packing.method.relax_steps": Label("Relaxation steps"),
    "packing.method.max_unbalanced": Label("Largest unbalanced force"),
    "packing.method.max_steps": Label("Packing step limit"),
    "packing.method.numerics.time_step_factor": Label("Packing time step factor"),
    "packing.method.numerics.damping": Label("Packing damping"),
    "packing.method.numerics.threads": Label("Packing threads"),
    "packing.method.contacts.young": Label("Packing contact stiffness", "Pa", "MPa"),
    "packing.method.contacts.poisson": Label("Packing shear stiffness ratio"),
    "packing.method.contacts.friction_angle": Label(
        "Packing friction angle", "rad", "deg"
    ),
    "packing.method.contacts.density": Label("Packing sphere density", "kg/m^3"),
    f"protocol.{LOADING}": Label("Test"),
    "numerics.time_step_factor": Label("Time step factor"),
    "numerics.damping": Label("Damping"),
    "numerics.threads": Label("Threads"),
}
"""The label of each setting that a study can vary, by its dotted path, but for
those of the test. A test checks that none is missing."""


def labels(variations: Sequence[Variation]) -> dict[str, str]:
    """Return the label of each of a study's variations, by name.

    No two are alike: if two came out the same, all are their names.
    """
    found = {one.name: variation_label(one.values, one.kind) for one in variations}
    if len(set(found.values())) < len(found):
        return {name: name for name in found}
    return found


def variation_label(values: dict[str, JsonValue], kind: KindOfTest) -> str:
    """Return a variation's label: each value it sets, in the study's order."""
    settings = [leaf for path, value in values.items() for leaf in _leaves(path, value)]
    return ", ".join(_said(*setting, kind) for setting in settings) or BASE


def _leaves(path: str, value: JsonValue) -> Iterator[tuple[str, JsonValue]]:
    """Yield the settings that a value sets: several, if it's a table."""
    if isinstance(value, dict):
        for name, inner in value.items():
            yield from _leaves(f"{path}.{name}", inner)
    else:
        yield path, value


def _said(path: str, value: JsonValue, kind: KindOfTest) -> str:
    """Return a setting's label, its value, and its unit if it has one."""
    about = LABELS.get(path)
    if about is not None:
        label, unit, size = about.label, about.shown, about.size
    else:
        label, setting = _of_the_test(path, kind)
        unit, size = setting.shown, setting.size
    text = _written(value, size)
    return f"{label} {text}" if unit == "1" else f"{label} {text} {unit}"


def _of_the_test(path: str, kind: KindOfTest) -> tuple[str, Setting]:
    """Return a test's setting by its path, with its label and its group's."""
    _, name, *inner = path.split(".")
    found = kind.about.settings[name]
    if isinstance(found, Group):
        setting = found.settings[inner[0]]
        return f"{found.label}: {setting.label}", setting
    return found.label, found


def _written(value: JsonValue, size: float) -> str:
    """Return a value in the unit it's shown in, which is worth `size`."""
    if isinstance(value, list):
        between = ", " if any(isinstance(one, str) for one in value) else " by "
        return between.join(_written(one, size) for one in value)
    if isinstance(value, int | float):
        return _number(value, size)
    return str(value)


def _number(value: float, size: float) -> str:
    """Return a number with the digits that the study gives it, and no others."""
    given = len(Decimal(repr(value)).normalize().as_tuple().digits)
    digits = min(max(given, LEAST_DIGITS), MOST_DIGITS)
    shown = value / size
    first = math.floor(math.log10(abs(shown))) if shown else 0
    text = f"{shown:,.{max(0, digits - 1 - first)}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text
