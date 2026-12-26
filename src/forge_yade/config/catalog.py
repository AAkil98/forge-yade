# SPDX-License-Identifier: MIT
"""The catalog: reusable definitions that studies name (ARCH-5).

Each entry is `catalog/<kind>/<name>.toml`, checked against its kind's
schema the first time it's read. A protocol is checked against its kind of
test, a plugin: `catalog/tests/<name>/`, or forge's own if there's none by
that name (decision 0032).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from forge_yade.config.files import ConfigError, read_as
from forge_yade.config.plugins import OWN, TESTS, read_kind
from forge_yade.schemas.base import CatalogName, Model
from forge_yade.schemas.catalog import Material, PackingRecipe, Protocol, Specimen
from forge_yade.schemas.plugins import LOADING, ScriptError, SettingsError

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from forge_yade.schemas.plugins import KindOfTest

PROTOCOLS = "protocols"
"""The catalog's folder of test protocols."""

KINDS: dict[str, type[Model]] = {
    "materials": Material,
    "packings": PackingRecipe,
    "specimens": Specimen,
    PROTOCOLS: Protocol,
}
"""The catalog's folders, with the schema of their entries."""

_NAME = TypeAdapter(CatalogName)


class Catalog:
    """The catalog of a repo, or of the tests' examples."""

    def __init__(self, root: Path) -> None:
        """Read entries from `root/catalog/`, naming them from `root` in messages."""
        self.root = root
        self._read: dict[tuple[str, str], Model] = {}
        self._kinds: dict[str, KindOfTest] = {}

    def entry(self, kind: str, name: str) -> Model:
        """Return the entry of a kind by its name, checked (EXP-1)."""
        schema = KINDS.get(kind)
        if schema is None:
            folders = ", ".join(KINDS)
            message = f"catalog/{kind}: not a catalog folder; they are {folders}"
            raise ConfigError(message)
        _check_name(name, f"catalog/{kind}/{name}.toml")
        key = (kind, name)
        if key not in self._read:
            shown = f"catalog/{kind}/{name}.toml"
            path = self.root / shown
            if not path.is_file():
                message = f"{shown} doesn't exist"
                raise ConfigError(message)
            check = self.settled if kind == PROTOCOLS else schema.model_validate
            self._read[key] = read_as(path, check, shown)
        return self._read[key]

    def specimen(self, name: str) -> Specimen:
        """Return a specimen by its name."""
        return _as(self.entry("specimens", name), Specimen)

    def packing(self, name: str) -> PackingRecipe:
        """Return a packing recipe by its name."""
        return _as(self.entry("packings", name), PackingRecipe)

    def material(self, name: str) -> Material:
        """Return a material by its name."""
        return _as(self.entry("materials", name), Material)

    def protocol(self, name: str) -> Protocol:
        """Return a test protocol by its name, with every setting's value."""
        return _as(self.entry(PROTOCOLS, name), Protocol)

    def kind_of_test(self, name: str) -> KindOfTest:
        """Return a kind of test by its name, read from its plugin."""
        if name not in self._kinds:
            shown = f"{TESTS}/{name}"
            _check_name(name, shown)
            folders = [self.root / TESTS / name, OWN / name]
            folder = next((path for path in folders if path.is_dir()), None)
            if folder is None:
                message = f"{shown}/ doesn't exist, so there's no such kind of test"
                raise ConfigError(message)
            self._kinds[name] = read_kind(folder, shown)
        return self._kinds[name]

    def settled(self, given: Mapping[str, object]) -> Protocol:
        """Return a protocol with every setting's value, checked by its plugin.

        `given` holds the kind of test, and the values that differ from its
        settings' defaults. Raises `SettingsError` with every problem.
        """
        name = given.get(LOADING)
        if not isinstance(name, str):
            raise SettingsError([((LOADING,), "it must name a kind of test")])
        try:
            kind = self.kind_of_test(name)
        except ConfigError as error:
            lines = str(error).splitlines()
            raise SettingsError([((LOADING,), line) for line in lines]) from error
        values = {key: value for key, value in given.items() if key != LOADING}
        settings = kind.about.complete(values)
        try:
            clashes = kind.problems(settings)
        except ScriptError as error:
            clashes = [str(error)]
        if clashes:
            raise SettingsError([((), clash) for clash in clashes])
        return Protocol.model_validate({LOADING: name, **settings})


def _check_name(name: str, shown: str) -> None:
    """Refuse a name that could be a path out of the catalog."""
    try:
        _NAME.validate_python(name, strict=True)
    except ValidationError as error:
        message = f"{shown}: not a catalog name"
        raise ConfigError(message) from error


def _as[T: Model](entry: Model, schema: type[T]) -> T:
    """Return an entry as its kind's model, which KINDS guarantees."""
    if not isinstance(entry, schema):
        message = f"expected a {schema.__name__}, read a {type(entry).__name__}"
        raise TypeError(message)
    return entry
