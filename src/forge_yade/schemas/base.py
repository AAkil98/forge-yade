# SPDX-License-Identifier: MIT
"""What every schema shares: strict models, units and names."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Annotated

from pydantic import BaseModel, ConfigDict, Field, ValidationError

if TYPE_CHECKING:
    from pathlib import Path


class Model(BaseModel):
    """A strict, frozen model (EXP-1, DATA-6).

    Unknown keys and wrong types are errors, not warnings. Values aren't
    converted, except an integer into a float field, so that `1` and `1.0`
    there give the same value. NaN and infinity are refused. Each field's
    docstring is its description, which the reference documentation shows.

    Validate files that forge writes as JSON (`model_validate_json`): strict
    mode accepts a timestamp as an ISO 8601 string only there. From Python
    data (`model_validate`) it wants a `datetime`, and refuses the string.
    TOML configs are fine as Python data, since `tomllib` returns dates as
    `datetime` objects. Pydantic 2.13.5, checked on 2026-12-19.
    """

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        allow_inf_nan=False,
        use_attribute_docstrings=True,
    )


# Numbers, each with its SI unit (EXP-2); "1" marks a dimensionless number.
Metre = Annotated[float, Field(json_schema_extra={"unit": "m"})]
Pascal = Annotated[float, Field(json_schema_extra={"unit": "Pa"})]
Radian = Annotated[float, Field(json_schema_extra={"unit": "rad"})]
KilogramPerCubicMetre = Annotated[float, Field(json_schema_extra={"unit": "kg/m^3"})]
PerSecond = Annotated[float, Field(json_schema_extra={"unit": "1/s"})]
Second = Annotated[float, Field(json_schema_extra={"unit": "s"})]
Byte = Annotated[int, Field(json_schema_extra={"unit": "B"})]
Dimensionless = Annotated[float, Field(json_schema_extra={"unit": "1"})]
Integer = Annotated[int, Field(json_schema_extra={"unit": "1"})]

# Names, which also name files, so they can't climb out of their folder.
_FILE_NAME = r"^[a-z0-9]+(-[a-z0-9]+)*$"

CatalogName = Annotated[str, Field(pattern=_FILE_NAME)]
"""A catalog entry's name: its file name without `.toml` (ARCH-5)."""

StudyName = Annotated[str, Field(pattern=_FILE_NAME)]
"""A study's name: its folder in `studies/` (EXP-3)."""

MetricName = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
"""A metric's name, as the analysis code defines it (§2.1)."""

DottedPath = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$")]
"""A parameter, named by its dotted path, such as `protocol.strain_rate` (§6.1).

Its first name is the part of the configuration it sets: `specimen`,
`packing`, `material`, `protocol` or `numerics`."""

Text = Annotated[str, Field(min_length=1)]

# Checksums and IDs, in lowercase hex (DATA-6).
Sha256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
"""A SHA-256 checksum, or an ID made from one (EXP-6)."""

Digest = Annotated[str, Field(pattern=r"^sha256:[0-9a-f]{64}$")]
"""An image digest, such as the environment ID (ENV-9)."""


class Column(Model):
    """A column of a table that forge writes (DATA-5)."""

    name: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    """The column's name, as its CSV header says."""

    unit: Text
    """Its SI unit, or 1 when it has none (EXP-2)."""

    meaning: Text
    """What the column holds."""


class Array(Model):
    """An array of a `.npz` file that forge writes (DATA-5)."""

    name: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]*$")]
    """The array's name in the file."""

    dtype: Text
    """Its NumPy data type, such as `float64`."""

    shape: Text
    """Its shape, with `n` for a number that varies, such as `(n, 3)`."""

    unit: Text
    """Its SI unit, or 1 when it has none (EXP-2)."""

    meaning: Text
    """What the array holds."""


# Reading files that name their format version, as ARCH-11 asks.


class FormatError(Exception):
    """A file this forge can't read; the message names the file."""


def read_versioned[T: Model](
    path: Path, schema: type[T], reads: tuple[str, ...], shown: str | None = None
) -> T:
    """Read a JSON file whose `format` key names its version (ARCH-11).

    A version this forge doesn't read, given in `reads`, is refused first,
    with the file and the version named, before anything else is checked.
    Messages name the file as `shown`, by default its path.
    """
    name = str(path) if shown is None else shown
    raw = path.read_bytes()
    try:
        data = json.loads(raw)
    except ValueError as error:
        message = f"{name}: not JSON: {error}"
        raise FormatError(message) from error
    version = data.get("format") if isinstance(data, dict) else None
    if version not in reads:
        known = ", ".join(reads)
        message = f"{name}: unknown format {version!r}; this forge reads {known}"
        raise FormatError(message)
    try:
        return schema.model_validate_json(raw)
    except ValidationError as error:
        message = f"{name}: {error}"
        raise FormatError(message) from error
