# SPDX-License-Identifier: MIT
"""The catalog: reusable definitions that studies name (ARCH-5).

Each entry is `catalog/<kind>/<name>.toml`, checked against its kind's
schema the first time it's read.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from forge_yade.config.files import ConfigError, read
from forge_yade.schemas.base import CatalogName, Model
from forge_yade.schemas.catalog import (
    Material,
    PackingRecipe,
    Specimen,
    UniaxialCompression,
)

if TYPE_CHECKING:
    from pathlib import Path

KINDS: dict[str, type[Model]] = {
    "materials": Material,
    "packings": PackingRecipe,
    "specimens": Specimen,
    "protocols": UniaxialCompression,
}
"""The catalog's folders, with the schema of their entries."""

_NAME = TypeAdapter(CatalogName)


class Catalog:
    """The catalog of a repo, or of the tests' examples."""

    def __init__(self, root: Path) -> None:
        """Read entries from `root/catalog/`, naming them from `root` in messages."""
        self.root = root
        self._read: dict[tuple[str, str], Model] = {}

    def entry(self, kind: str, name: str) -> Model:
        """Return the entry of a kind by its name, checked (EXP-1)."""
        schema = KINDS.get(kind)
        if schema is None:
            folders = ", ".join(KINDS)
            message = f"catalog/{kind}: not a catalog folder; they are {folders}"
            raise ConfigError(message)
        try:
            _NAME.validate_python(name, strict=True)
        except ValidationError as error:
            message = f"catalog/{kind}/{name}.toml: not a catalog name"
            raise ConfigError(message) from error
        key = (kind, name)
        if key not in self._read:
            shown = f"catalog/{kind}/{name}.toml"
            path = self.root / shown
            if not path.is_file():
                message = f"{shown} doesn't exist"
                raise ConfigError(message)
            self._read[key] = read(path, schema, shown)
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

    def protocol(self, name: str) -> UniaxialCompression:
        """Return a test protocol by its name."""
        return _as(self.entry("protocols", name), UniaxialCompression)


def _as[T: Model](entry: Model, schema: type[T]) -> T:
    """Return an entry as its kind's model, which KINDS guarantees."""
    if not isinstance(entry, schema):
        message = f"expected a {schema.__name__}, read a {type(entry).__name__}"
        raise TypeError(message)
    return entry
