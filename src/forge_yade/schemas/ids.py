# SPDX-License-Identifier: MIT
"""IDs: the SHA-256 of a validated model's canonical JSON (DATA-6, EXP-6).

Validation has already converted every value to its schema's type, so an ID
doesn't depend on key order, formatting, or how a config writes a number.
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from forge_yade.schemas.base import Model


def canonical_json(model: Model) -> bytes:
    """Return a model's canonical JSON: the bytes its ID is the hash of.

    Sorted keys, no whitespace, UTF-8, no NaN or infinity, and each number in
    the shortest form that reads back as the same value (DATA-5). Optional
    fields left unset are left out, so adding one changes no existing ID
    (decision 0008).
    """
    data = model.model_dump(mode="json", exclude_none=True)
    text = json.dumps(
        data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    return text.encode()


def identity_id(model: Model) -> str:
    """Return the ID of an identity: the SHA-256 of its canonical JSON, in hex."""
    return hashlib.sha256(canonical_json(model)).hexdigest()
