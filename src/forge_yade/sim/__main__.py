# SPDX-License-Identifier: MIT
"""The entry YADE starts, for a packing or a run (decision 0012).

The launcher starts it on the threads the inputs ask for (REPRO-5)::

    yade -j<threads> -n -x <package>/sim/__main__.py packing <packing-dir>
    yade -j<threads> -n -x <package>/sim/__main__.py run <run-dir> <packing-dir>
        <loading.py> <measures>

`<loading.py>` is the script of the run's kind of test, and `<measures>` names
what it records, in order, separated by commas (decision 0032).

It makes the packing or carries out the run. Then, last, it writes
`outcome.json` into the packing or run directory: the YADE version, the
steps run and, if a `FailedError` stopped the simulation, why (EXP-11). It
exits with 0 if the simulation ran to its end, 1 if it failed, and 2 for
arguments it can't use.

Anything else it leaves to YADE, which prints the traceback and exits with
1, or aborts on a blow-up in CPM: either way without an outcome, which the
launcher reads as such (run-directory.md §5).
"""

from __future__ import annotations

import sys
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from yade import config
from yade.wrapper import Omega

from forge_yade.schemas.run_directory import FORMAT, Outcome, Stopped
from forge_yade.sim import FailedError
from forge_yade.sim.files import write_outcome
from forge_yade.sim.packing import generate
from forge_yade.sim.run import run

if TYPE_CHECKING:
    from collections.abc import Callable, Sequence

USAGE = (
    "usage: sim/__main__.py packing <packing-dir>"
    " | run <run-dir> <packing-dir> <loading.py> <measures>"
)

USAGE_ERROR = 2
"""The exit status for arguments the entry can't use."""


def main(arguments: Sequence[str]) -> int:
    """Make the packing or carry out the run `arguments` name; return the status."""
    work: Callable[[], None]
    match list(arguments):
        case ["packing", packing]:
            directory = Path(packing)
            work = partial(generate, directory)
        case ["run", run_directory, packing, loading, measures]:
            directory = Path(run_directory)
            names = measures.split(",")
            work = partial(run, directory, Path(packing), Path(loading), names)
        case _:
            print(USAGE, file=sys.stderr)
            return USAGE_ERROR
    failure = None
    try:
        work()
    except FailedError as error:
        failure = Stopped(reason=error.reason, message=str(error), step=error.step)
        print(f"forge: failed ({error.reason}): {error}", file=sys.stderr)
    outcome = Outcome(
        format=FORMAT,
        yade_version=config.version,
        steps=Omega().iter,
        failure=failure,
    )
    write_outcome(directory, outcome)
    return 0 if failure is None else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
