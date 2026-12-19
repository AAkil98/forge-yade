# SPDX-License-Identifier: MIT
"""The simulation side: the code that runs inside YADE (§5.2).

Only this package imports YADE (ARCH-1), and it imports nothing of forge's
but `schemas/` (ARCH-9). It reads and writes only run and packing
directories (ARCH-2).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from forge_yade.schemas.run_directory import FailureReason


class FailedError(Exception):
    """A simulation that ended without its outputs (EXP-11).

    The launcher records it in `failure.json` (run-directory.md §5).
    """

    def __init__(
        self, *, reason: FailureReason, message: str, step: int | None
    ) -> None:
        """Record why it failed, and at which step, if it got as far as stepping."""
        super().__init__(message)
        self.reason: FailureReason = reason
        self.step = step
