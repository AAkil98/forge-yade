# SPDX-License-Identifier: MIT
"""A data store's `store.json` (docs/interfaces/data-store.md, DATA-15).

The file marks a folder as a data store and names its layout's version.
Readers refuse a version they don't know (ARCH-11). Version 1 stopped being
a draft on 2026-12-22, when M1's pilot wrote the first real runs to a store
(decisions 0010 and 0016).
"""

from __future__ import annotations

from datetime import timedelta
from typing import Literal

from pydantic import AwareDatetime, field_validator

from forge_yade.schemas.base import Model

Format = Literal["data-store/1"]

FORMAT: Format = "data-store/1"
"""The layout's version this forge writes."""

READS = (FORMAT,)
"""Every layout version this forge reads (ARCH-11)."""

STORE_FILE = "store.json"
"""The file at a store's root that marks it as a store."""

FOLDERS = ("packings", "runs", "results", "lab")
"""The folders a store holds at its top level, in the layout's order."""


class StoreFile(Model):
    """A data store's `store.json`, written once, when the store is made."""

    format: Format
    """The layout's version."""

    created: AwareDatetime
    """When the store was made: UTC, to the second. For people; nothing reads it."""

    @field_validator("created")
    @classmethod
    def _utc_to_the_second(cls, value: AwareDatetime) -> AwareDatetime:
        if value.utcoffset() != timedelta(0):
            message = "must be in UTC"
            raise ValueError(message)
        if value.microsecond:
            message = "must be to the second"
            raise ValueError(message)
        return value
