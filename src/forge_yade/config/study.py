# SPDX-License-Identifier: MIT
"""Loading a study and resolving its variations (EXP-3, ARCH-5).

A study is checked twice: its file against its schema, then each variation
once resolved, since the values that overrides, sweeps and listed
variations set are checked only by their parameter's own schema (EXP-1).

A dotted path starts with the part of the configuration it sets:
`specimen`, `packing`, `material`, `protocol` or `numerics`, for example
`protocol.strain_rate` or `packing.particles.radius`. Resolving a variation:

1. its values join the base's overrides. A parameter is set in one place:
   a path that's in both, or that names a table another path sets inside,
   is refused, as is a path that names no parameter;
2. `specimen` paths come first, since they choose the packing recipe and
   the material, by catalog name;
3. each part is its catalog entry, or `[base.numerics]`, with the values
   set, then checked again: by its schema, or by its plugin for a protocol
   (decision 0031).

Each variation is named from its values (EXP-3), and two variations with
the same name are refused, since they would be the same variation.

A key metric must be one of the results of the variations' kind of test.
Otherwise a misspelled one would be found only once the study's results are
compared, after all its runs (REPRO-6).
"""

from __future__ import annotations

import copy
import itertools
import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from pydantic import JsonValue, TypeAdapter, ValidationError

from forge_yade.config.catalog import Catalog
from forge_yade.config.files import ConfigError, dotted, located, read
from forge_yade.schemas.base import StudyName
from forge_yade.schemas.plugins import SettingsError
from forge_yade.schemas.study import Numerics, StudyConfig

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from forge_yade.config.files import Table
    from forge_yade.schemas.base import Model
    from forge_yade.schemas.catalog import Material, PackingRecipe, Protocol
    from forge_yade.schemas.plugins import KindOfTest
    from forge_yade.schemas.study import Base, StudySettings

PARTS = ("specimen", "packing", "material", "protocol", "numerics")
"""What a dotted path's first name may be: the part it sets."""

_NAME = TypeAdapter(StudyName)


@dataclass(frozen=True)
class Setting:
    """A value that a study sets by its dotted path, and where it's set."""

    path: str
    value: JsonValue
    where: str

    def __str__(self) -> str:
        """Show the setting as messages name it."""
        return f"{self.where} {self.path} = {self.value!r}"


@dataclass(frozen=True)
class Names:
    """The catalog names a variation was resolved from (decision 0008)."""

    specimen: str
    packing: str
    material: str
    protocol: str


@dataclass(frozen=True)
class Variation:
    """One variation of a study: catalog names looked up, values set (ARCH-5)."""

    name: str
    """Its name, derived from `values` (EXP-3): see `variation_name`."""

    values: dict[str, JsonValue]
    """What sets it apart from the base: its sweep values or listed values,
    by dotted path. Empty when the study has one variation, the base."""

    names: Names
    """The catalog names it was resolved from."""

    packing: PackingRecipe
    """The packing recipe."""

    material: Material
    """The material."""

    protocol: Protocol
    """The test protocol, with every setting's value."""

    kind: KindOfTest
    """The protocol's kind of test."""

    numerics: Numerics
    """The numerical settings."""


@dataclass(frozen=True)
class Study:
    """A study's config, checked, and its variations, resolved."""

    name: str
    """The study's name: its folder in `studies/`."""

    config: StudyConfig
    """Its config."""

    variations: list[Variation]
    """Its variations, in order: a sweep's combinations vary the last axis
    fastest."""


def check_name(name: str) -> str:
    """Return the name if it can be a study's, or refuse it."""
    try:
        return _NAME.validate_python(name, strict=True)
    except ValidationError as error:
        message = f"not a study's name: {name!r}; use lowercase letters, digits and -"
        raise ConfigError(message) from error


def load_study(root: Path, name: str, catalog: Catalog | None = None) -> Study:
    """Load the study `root/studies/<name>/` and resolve its variations.

    Every problem found is in the error, one per line, each naming its file.
    """
    check_name(name)
    shown = f"studies/{name}/study.toml"
    path = root / shown
    if not path.is_file():
        message = f"no study named {name!r}: {shown} doesn't exist"
        raise ConfigError(message)
    config = read(path, StudyConfig, shown)
    variations = resolve(config, catalog or Catalog(root), shown)
    return Study(name=name, config=config, variations=variations)


def resolve(config: StudyConfig, catalog: Catalog, shown: str) -> list[Variation]:
    """Resolve every variation of a study whose file is `shown` (ARCH-5)."""
    base = [
        Setting(path, value, "[base.overrides]")
        for path, value in config.base.overrides.items()
    ]
    resolved = []
    problems: list[str] = []
    named: set[str] = set()
    for values, own in _variations(config):
        name = variation_name(values)
        if name in named:
            problem = f"variation {name!r} is defined twice; define each once (EXP-3)"
            if problem not in problems:
                problems.append(problem)
            continue
        named.add(name)
        try:
            resolved.append(_resolve(name, config.base, values, [*base, *own], catalog))
        except ConfigError as error:
            # A sweep repeats a bad value in each combination: report it once.
            problems += [p for p in str(error).splitlines() if p not in problems]
    # If no variation resolved, the kind of test isn't known: the next check
    # finds any unknown metric.
    kinds = {variation.kind.name: variation.kind for variation in resolved}
    for kind in kinds.values():
        problems += _unknown_metrics(config.study, kind)
    if problems:
        raise ConfigError("\n".join(f"{shown}: {p}" for p in problems))
    return resolved


def _unknown_metrics(settings: StudySettings, kind: KindOfTest) -> list[str]:
    """Return a problem for each key metric that a kind of test doesn't have."""
    known = list(kind.about.results)
    names = [key if isinstance(key, str) else key.name for key in settings.key_metrics]
    return [
        f"study.key_metrics.{position}: no metric {name!r};"
        f" {kind.name} has {', '.join(known)}"
        for position, name in enumerate(names, start=1)
        if name not in known
    ]


def variation_name(values: dict[str, JsonValue]) -> str:
    """Return a variation's name: stable, readable, and derived from its values.

    A study's only variation, when it sets nothing of its own, is `base`.
    Otherwise the name lists each value as `path=value`, sorted by path and
    joined by `, `, such as `specimen.material=cc-400-cpm`. Strings are
    written bare and other values as compact JSON, so the name doesn't
    depend on the order a config lists its values in.
    """
    if not values:
        return "base"
    return ", ".join(f"{path}={_shown(values[path])}" for path in sorted(values))


def _shown(value: JsonValue) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def _variations(
    config: StudyConfig,
) -> list[tuple[dict[str, JsonValue], list[Setting]]]:
    """Return each variation's values, and the settings they make."""
    if config.variations is not None:
        return [
            (dict(listed), [Setting(p, v, f"variation {n}") for p, v in listed.items()])
            for n, listed in enumerate(config.variations, start=1)
        ]
    paths = list(config.sweep)
    found = []
    for combination in itertools.product(*config.sweep.values()):
        values = dict(zip(paths, combination, strict=True))
        found.append((values, [Setting(p, v, "[sweep]") for p, v in values.items()]))
    return found


def _resolve(
    name: str,
    base: Base,
    values: dict[str, JsonValue],
    settings: list[Setting],
    catalog: Catalog,
) -> Variation:
    """Resolve one variation, or raise every problem found, one per line."""
    problems = _check_paths(settings)
    if problems:
        raise ConfigError("\n".join(problems))
    part = {p: [s for s in settings if s.path.split(".")[0] == p] for p in PARTS}
    specimen = _part(
        catalog.specimen,
        base.specimen,
        f"[base] specimen = {base.specimen!r}",
        part["specimen"],
        problems,
    )
    packing = material = None
    if specimen is not None:
        packing = _part(
            catalog.packing,
            specimen.packing,
            _chosen_by(part["specimen"], "packing", specimen.packing, base.specimen),
            part["packing"],
            problems,
        )
        material = _part(
            catalog.material,
            specimen.material,
            _chosen_by(part["specimen"], "material", specimen.material, base.specimen),
            part["material"],
            problems,
        )
    protocol = _entry(
        catalog.protocol,
        base.protocol,
        f"[base] protocol = {base.protocol!r}",
        problems,
    )
    if protocol is not None:
        protocol = _set(protocol, part["protocol"], problems, catalog.settled)
    numerics = _set(base.numerics, part["numerics"], problems)
    # Each part is None exactly when a problem was found in it.
    if (
        specimen is None
        or packing is None
        or material is None
        or protocol is None
        or numerics is None
    ):
        raise ConfigError("\n".join(problems))
    return Variation(
        name=name,
        values=values,
        names=Names(
            specimen=base.specimen,
            packing=specimen.packing,
            material=specimen.material,
            protocol=base.protocol,
        ),
        packing=packing,
        material=material,
        protocol=protocol,
        kind=catalog.kind_of_test(protocol.loading),
        numerics=numerics,
    )


def _check_paths(settings: list[Setting]) -> list[str]:
    """Return the problems of where the settings point, before any is applied."""
    problems = [
        f"{s}: no such parameter; a path starts with {', '.join(PARTS)}"
        for s in settings
        if s.path.split(".")[0] not in PARTS
    ]
    for first, second in itertools.combinations(settings, 2):
        one, other = f"{first.path}.", f"{second.path}."
        if one.startswith(other) or other.startswith(one):
            problems.append(
                f"{first} and {second}: each parameter is set in one place only"
            )
    return problems


def _chosen_by(settings: list[Setting], field: str, name: str, specimen: str) -> str:
    """Say what chose a specimen's packing recipe or material, for messages."""
    path = f"specimen.{field}"
    setting = next((s for s in settings if s.path == path), None)
    if setting is not None:
        return str(setting)
    return f"catalog/specimens/{specimen}.toml {field} = {name!r}"


def _part[T: Model](
    get: Callable[[str], T],
    name: str,
    origin: str,
    settings: list[Setting],
    problems: list[str],
) -> T | None:
    """Look up a catalog entry, then set its values; None if a problem was found.

    `origin` says what named the entry, for messages.
    """
    entry = _entry(get, name, origin, problems)
    return None if entry is None else _set(entry, settings, problems)


def _entry[T: Model](
    get: Callable[[str], T], name: str, origin: str, problems: list[str]
) -> T | None:
    """Look up a catalog entry; None if a problem was found, added to `problems`."""
    try:
        return get(name)
    except ConfigError as error:
        problems.extend(f"{origin}: {p}" for p in str(error).splitlines())
        return None


def _set[T: Model](
    entry: T,
    settings: list[Setting],
    problems: list[str],
    check: Callable[[Table], T] | None = None,
) -> T | None:
    """Return the entry with the settings' values, checked again.

    `check` checks them, or else the entry's own schema. Problems go into
    `problems`, and the entry is then None.
    """
    if not settings:
        return entry
    data: dict[str, Any] = entry.model_dump()
    found = len(problems)
    for setting in settings:
        *parents, last = setting.path.split(".")[1:]
        table: Any = data
        for key in parents:
            table = table.get(key) if isinstance(table, dict) else None
        if not isinstance(table, dict) or last not in table:
            problems.append(f"{setting}: no such parameter")
            continue
        table[last] = copy.deepcopy(setting.value)
    if len(problems) > found:
        return None
    try:
        return (check or type(entry).model_validate)(data)
    except (ValidationError, SettingsError) as error:
        part = settings[0].path.split(".")[0]
        for location, what in located(error):
            where = ".".join(filter(None, (part, dotted(location))))
            cause = next(
                (s for s in settings if f"{where}.".startswith(f"{s.path}.")), None
            )
            if cause is None:
                problems.append(f"{where}, once set: {what}")
            elif cause.path == where:
                problems.append(f"{cause}: {what}")
            else:
                problems.append(f"{cause}: {where}: {what}")
        return None
