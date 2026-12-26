# SPDX-License-Identifier: MIT
"""Reading a TOML config into its schema, with errors that name the file."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

from pydantic import ValidationError

from forge_yade.schemas.plugins import SettingsError

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from forge_yade.schemas.base import Model

Table = dict[str, object]
"""A TOML file's contents, or a table of it."""


class ConfigError(Exception):
    """Configs that can't be used: each line names a file and what's wrong (EXP-1)."""


def read[T: Model](path: Path, schema: type[T], shown: str) -> T:
    """Read a TOML config and check it against its schema (EXP-1).

    `shown` is the file's name in messages, such as its path in the repo.
    """
    return read_as(path, schema.model_validate, shown)


def read_as[T: Model](path: Path, check: Callable[[Table], T], shown: str) -> T:
    """Read a TOML config as `check` makes it, which says what's wrong with it."""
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
        return check(data)
    except (ValidationError, SettingsError) as error:
        message = "\n".join(f"{shown}: {p}" for p in problems(error))
        raise ConfigError(message) from error


def problems(error: ValidationError | SettingsError) -> list[str]:
    """Return each of an error's problems: where it is, then what it is."""
    return [
        f"{dotted(where)}: {what}" if where else what for where, what in located(error)
    ]


def located(
    error: ValidationError | SettingsError,
) -> list[tuple[tuple[int | str, ...], str]]:
    """Return where each of an error's problems is, and what it is."""
    if isinstance(error, SettingsError):
        return [(where, what) for where, what in error.problems]
    return [(item["loc"], item["msg"]) for item in error.errors(include_url=False)]


def dotted(loc: tuple[int | str, ...]) -> str:
    """Return a pydantic error location as a dotted path, such as `study.seed`.

    List positions count from 1, as people do: `key_metrics.2`.
    """
    return ".".join(str(part + 1) if isinstance(part, int) else part for part in loc)
