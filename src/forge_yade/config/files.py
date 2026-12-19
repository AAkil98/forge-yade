# SPDX-License-Identifier: MIT
"""Reading a TOML config into its schema, with errors that name the file."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

from pydantic import ValidationError

if TYPE_CHECKING:
    from pathlib import Path

    from forge_yade.schemas.base import Model


class ConfigError(Exception):
    """Configs that can't be used: each line names a file and what's wrong (EXP-1)."""


def read[T: Model](path: Path, schema: type[T], shown: str) -> T:
    """Read a TOML config and check it against its schema (EXP-1).

    `shown` is the file's name in messages, such as its path in the repo.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        message = f"{shown}: no such file"
        raise ConfigError(message) from error
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        message = f"{shown}: not TOML: {error}"
        raise ConfigError(message) from error
    try:
        return schema.model_validate(data)
    except ValidationError as error:
        message = "\n".join(f"{shown}: {p}" for p in problems(error))
        raise ConfigError(message) from error


def problems(error: ValidationError) -> list[str]:
    """Return each of a validation error's problems: where it is, then what it is."""
    found = []
    for item in error.errors(include_url=False):
        where = dotted(item["loc"])
        found.append(f"{where}: {item['msg']}" if where else item["msg"])
    return found


def dotted(loc: tuple[int | str, ...]) -> str:
    """Return a pydantic error location as a dotted path, such as `study.seed`.

    List positions count from 1, as people do: `key_metrics.2`.
    """
    return ".".join(str(part + 1) if isinstance(part, int) else part for part in loc)
