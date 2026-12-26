# SPDX-License-Identifier: MIT
"""One run: a specimen built from its packing, loaded by its test's plugin.

`run` reads the run directory's `inputs.json` and the packing directory it
names, and writes the run's outputs into the run directory, and nowhere
else (ARCH-2). It reads the packing by ID and checksum (decision 0012).
YADE starts it through the entry, `__main__.py`, which writes
`outcome.json`; writing `provenance.json` or `failure.json` is the
launcher's (run-directory.md §4 and §5).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from yade.wrapper import Omega

from forge_yade.schemas.catalog import MAX_STEPS
from forge_yade.schemas.run_directory import (
    INPUTS_FILE,
    SERIES_COLUMNS,
    SERIES_FILE,
    SNAPSHOTS,
    PackingInputs,
    RunInputs,
    read,
)
from forge_yade.sim import FailedError, specimen
from forge_yade.sim.files import packing_bytes
from forge_yade.sim.loading import Run, load
from forge_yade.sim.recorders import series
from forge_yade.sim.snapshots import Snapshots

if TYPE_CHECKING:
    from collections.abc import Sequence
    from pathlib import Path


def run(directory: Path, packing: Path, loading: Path, measures: Sequence[str]) -> None:
    """Carry out the run in `directory`, from the packing directory `packing`.

    `loading` is the `loading.py` of its kind of test, and `measures` names what
    it records, in order: the run's fingerprint covers both (decision 0031).

    Raises `FailedError` if YADE runs on another number of threads than the
    inputs ask for (REPRO-5), if `packing` holds another packing than the
    one they name, or one that isn't complete or has changed since (ARCH-2),
    or if the test fails (EXP-11).
    """
    identity = read(directory / INPUTS_FILE, RunInputs).identity
    threads = Omega().numThreads
    if threads != identity.numerics.threads:
        message = (
            f"the inputs ask for {identity.numerics.threads} threads,"
            f" and YADE runs on {threads}"
        )
        raise FailedError(reason="error", message=message, step=None)
    found = read(packing / INPUTS_FILE, PackingInputs).packing_id
    if found != identity.packing_id:
        message = (
            f"{packing.name} holds packing {found},"
            f" and the inputs name {identity.packing_id}"
        )
        raise FailedError(reason="error", message=message, step=None)
    data = packing_bytes(packing, identity.packing_id)
    omega = specimen.build(data, identity.material, identity.numerics)
    settings = identity.protocol.settings
    columns = [*(column.name for column in SERIES_COLUMNS), *measures]
    snapshots = Snapshots(directory / SNAPSHOTS, lambda: specimen.snapshot(omega))
    with series(directory / SERIES_FILE, columns) as write:
        reports = Run(omega, settings[MAX_STEPS], measures, write, snapshots)
        load(loading, omega, settings, reports)
    snapshots.finish()
