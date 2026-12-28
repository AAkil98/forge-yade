# SPDX-License-Identifier: MIT
"""What the app says when something fails (APP-13)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path


class CantOpenError(Exception):
    """Something that can't be shown, with the three answers that APP-13 asks for."""

    def __init__(
        self, *, what: str, means: str, then: str, log: Path | None = None
    ) -> None:
        """Keep the answers, and the log if there's one to open."""
        super().__init__(what)
        self.what = what
        """What happened."""
        self.means = means
        """What that means for the user's work."""
        self.then = then
        """What they can do next."""
        self.log = log
        """The full log, one click away."""


class NotYetError(CantOpenError):
    """Something that can be shown a little later."""
