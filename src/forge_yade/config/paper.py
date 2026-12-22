# SPDX-License-Identifier: MIT
"""Loading a paper's `paper.toml` (PAPER-6)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from pydantic import TypeAdapter, ValidationError

from forge_yade.config.files import ConfigError, read
from forge_yade.schemas.paper import PAPER_FILE, PaperConfig, PaperName

if TYPE_CHECKING:
    from pathlib import Path

PAPERS = "papers"
"""The repo's folder of papers (PAPER-6)."""

_NAME = TypeAdapter(PaperName)


def check_paper_name(name: str) -> str:
    """Return the name if it can be a paper's, or refuse it."""
    try:
        return _NAME.validate_python(name, strict=True)
    except ValidationError as error:
        message = f"not a paper's name: {name!r}; use lowercase letters, digits and -"
        raise ConfigError(message) from error


def load_paper(root: Path, name: str) -> PaperConfig:
    """Load the config of the paper in `root/papers/<name>/`."""
    check_paper_name(name)
    shown = f"{PAPERS}/{name}/{PAPER_FILE}"
    if not (root / shown).is_file():
        message = f"no paper named {name!r}: {shown} doesn't exist"
        raise ConfigError(message)
    return read(root / shown, PaperConfig, shown)
