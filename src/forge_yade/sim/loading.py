# SPDX-License-Identifier: MIT
"""Loading a specimen: a test plugin's `loading.py`, run in YADE (decision 0031).

The script says what happens to the specimen. It asks `Run` to make YADE step
and to record a row, so the step limit and the form of `series.csv` are the
same for every test (EXP-11). The contract is
`docs/interfaces/test-plugin.md`, §3.
"""

from __future__ import annotations

import math
import runpy
import traceback
from typing import TYPE_CHECKING, Any

from forge_yade.sim import FailedError

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping, Sequence
    from pathlib import Path

    from yade.wrapper import Omega

    from forge_yade.sim.snapshots import Snapshots


class Run:
    """What a test reports to while it loads the specimen."""

    def __init__(
        self,
        omega: Omega,
        max_steps: int,
        measures: Sequence[str],
        write: Callable[[Sequence[float]], None],
        snapshots: Snapshots,
    ) -> None:
        """Step `omega` up to `max_steps`, and give each row to `write`.

        Each of `snapshots` is taken at the step it's due.
        """
        self._omega = omega
        self._max_steps = max_steps
        self._measures = tuple(measures)
        self._write = write
        self._snapshots = snapshots

    def advance(self, steps: int) -> None:
        """Make YADE run this many steps, and take the snapshots due on the way.

        Raises `FailedError` before any of them if they would pass the step
        limit (EXP-11).
        """
        if steps < 1:
            message = f"a test advances by 1 step or more, not {steps}"
            raise ValueError(message)
        step = self._omega.iter
        if step + steps > self._max_steps:
            message = (
                f"the test hadn't stopped at step {step}, and"
                f" {steps} steps more would pass max_steps"
            )
            raise FailedError(reason="step-limit", message=message, step=step)
        end = step + steps
        while step < end:
            stop = min(end, self._snapshots.due)
            self._omega.run(stop - step, wait=True)
            step = stop
            if step == self._snapshots.due:
                self._snapshots.take()

    def record(self, **measures: float) -> None:
        """Record a row: the step, the time, and each measure by its name.

        Raises `FailedError` if a value isn't finite (EXP-11).
        """
        if set(measures) != set(self._measures):
            message = (
                f"a row holds {', '.join(self._measures)},"
                f" and the test gave {', '.join(measures) or 'nothing'}"
            )
            raise ValueError(message)
        row = [float(measures[name]) for name in self._measures]
        for name, value in zip(self._measures, row, strict=True):
            if not math.isfinite(value):
                message = f"{name} became {value}"
                step = self._omega.iter
                raise FailedError(reason="non-finite", message=message, step=step)
        self._write((self._omega.iter, self._omega.time, *row))


def load(script: Path, omega: Omega, settings: Mapping[str, Any], run: Run) -> None:
    """Run a plugin's `loading.py` on a built specimen, until the test is over.

    Whatever it raises fails the run, and says why (EXP-11). The log has the
    traceback.
    """
    try:
        runpy.run_path(str(script))["load"](omega, settings, run)
    except FailedError:
        raise
    except Exception as error:
        traceback.print_exc()
        message = f"{script.name} failed: {type(error).__name__}: {error}"
        raise FailedError(reason="error", message=message, step=omega.iter) from error
