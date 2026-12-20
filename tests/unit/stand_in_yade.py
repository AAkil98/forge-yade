# SPDX-License-Identifier: MIT
"""A stand-in for YADE, for the launcher's unit tests (decision 0012).

The launcher starts it as it would start YADE, with `--version` or with
the entry's arguments::

    stand_in_yade.py -j<threads> -n -x <entry> packing <packing-dir>
    stand_in_yade.py -j<threads> -n -x <entry> run <run-dir> <packing-dir>

It first prints how it was started, as JSON on a line of its own, then
ends as the environment variable `STAND_IN_PACKING` or `STAND_IN_RUN` says,
for a packing or a run, or else `STAND_IN`: one of `ENDINGS`, `complete` by
default. It reads none of the inputs, and imports nothing of forge's.
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable

VERSION = "2026.1.0"
"""The YADE version it says it is."""

STEPS = 200
"""The steps it says it ran."""

STARTED = "stand-in started: "
"""How its first line starts."""

BLOW_UP = (
    "\x1b[91mFATAL ERROR\x1b[0m> Law2_ScGeom_CpmPhys_Cpm:"
    " Verification `!math::isnan(sigmaN)' failed!"
)
"""What YADE prints before it aborts on a NaN in CPM, colours and all."""


def main(arguments: list[str]) -> int:
    """End as `STAND_IN` says; return the exit status."""
    if arguments == ["--version"]:
        print(f"Welcome to Yade {VERSION}\nYade version: {VERSION}")
        return 0
    _, _, _, _, kind, folder, *_ = arguments
    seen = {
        "arguments": arguments,
        "cwd": str(Path.cwd()),
        "home": os.environ.get("HOME"),
        "tmpdir": os.environ.get("TMPDIR"),
        "omp_num_threads": os.environ.get("OMP_NUM_THREADS"),
    }
    print(STARTED + json.dumps(seen), flush=True)
    directory = Path(folder)
    output = directory / ("packing.npz" if kind == "packing" else "series.csv")
    ending = (
        os.environ.get(f"STAND_IN_{kind.upper()}")
        or os.environ.get("STAND_IN")
        or "complete"
    )
    if ending not in ENDINGS:
        message = f"STAND_IN must be one of {sorted(ENDINGS)}, not {ending!r}"
        raise ValueError(message)
    return ENDINGS[ending](directory, output)


def complete(directory: Path, output: Path) -> int:
    """Run to the end: the output, then the outcome."""
    output.write_text("the output\n")
    outcome(directory)
    return 0


def step_limit(directory: Path, output: Path) -> int:
    """Fail at the step limit, as a `FailedError` would."""
    output.write_text("rows up to the limit\n")
    outcome(directory, failure={"reason": "step-limit", "step": STEPS})
    return 1


def blow_up(*_: Path) -> int:
    """Abort after CPM's failed NaN check."""
    print(BLOW_UP, file=sys.stderr, flush=True)
    os.abort()


def abort(*_: Path) -> int:
    """Abort for another reason."""
    print("terminate called without an active exception", flush=True)
    os.abort()


def exception(*_: Path) -> int:
    """Raise an exception nothing catches: Python prints it and exits with 1."""
    message = "the stand-in's uncaught exception"
    raise RuntimeError(message)


def exit_3(*_: Path) -> int:
    """Exit with a status the entry never uses."""
    return 3


def no_outcome(_: Path, output: Path) -> int:
    """Write the output and exit with 0, but no outcome."""
    output.write_text("the output\n")
    return 0


def no_output(directory: Path, _: Path) -> int:
    """Say it ran to its end, without its output."""
    outcome(directory)
    return 0


def bad_outcome(directory: Path, output: Path) -> int:
    """Write the output, then an outcome that isn't JSON."""
    output.write_text("the output\n")
    (directory / "outcome.json").write_text("{")
    return 0


def hang(*_: Path) -> int:
    """Run until stopped."""
    while True:
        time.sleep(1)


ENDINGS: dict[str, Callable[[Path, Path], int]] = {
    "complete": complete,
    "step-limit": step_limit,
    "blow-up": blow_up,
    "abort": abort,
    "exception": exception,
    "exit-3": exit_3,
    "no-outcome": no_outcome,
    "no-output": no_output,
    "bad-outcome": bad_outcome,
    "hang": hang,
}
"""The ways it can end, as `STAND_IN` names them, with what each does."""


def outcome(directory: Path, failure: dict[str, object] | None = None) -> None:
    """Write `outcome.json` as the entry would."""
    data: dict[str, object] = {
        "format": "run-directory/1",
        "yade_version": VERSION,
        "steps": STEPS,
    }
    if failure is not None:
        data["failure"] = failure | {"message": "the stand-in's failure"}
    (directory / "outcome.json").write_text(json.dumps(data))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
