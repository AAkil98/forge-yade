# SPDX-License-Identifier: MIT
"""What the simulation tests start from: the examples in tests/examples/.

The example packing is put in a 20 mm cube instead of 50 mm, so that each
packing takes about a second: about 70 spheres. Tests that load specimens
use 40 mm cubes, about 540 spheres, so the platens touch many of them. Its
values are made up (decision 0009 has the spike's).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from forge_yade.config.catalog import Catalog
from forge_yade.schemas.catalog import CpmValues
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.run_directory import (
    INPUTS_FILE,
    PACKING_FILE,
    PROVENANCE_FILE,
    PackingIdentity,
    RunIdentity,
)
from forge_yade.schemas.study import Numerics

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"
PACKING = EXAMPLES / "packing" / INPUTS_FILE
PACKING_PROVENANCE = EXAMPLES / "packing" / PROVENANCE_FILE
RUN = EXAMPLES / "complete-run" / INPUTS_FILE
BOX = 0.02

COMPRESSION = Catalog(EXAMPLES.parents[3]).kind_of_test("uniaxial-compression")
"""forge's own compression test."""

LOADING = COMPRESSION.folder / "loading.py"
MEASURES = tuple(COMPRESSION.about.measures)
"""What the entry is given of it, besides the run and its packing."""

SEATED_AT_ONCE = {"seating_strain": -1e-12}
"""The setting that the example run lacks, as those from before decision 0016
do. With this value, a falling stress ends the test from the start."""


def packing_directory(
    root: Path, seed: int = 1, box: float = BOX, **method: float
) -> Path:
    """Write a packing's inputs.json into a new folder of `root`, and return it.

    The recipe is the example's in a `box` cube, with `method`'s settings
    changed; the packing ID is recomputed to match (EXP-8).
    """
    data = json.loads(PACKING.read_text(encoding="utf-8"))
    identity = data["identity"]
    identity["seed"] = seed
    identity["recipe"]["shape"]["dimensions"] = [box, box, box]
    identity["recipe"]["method"].update(method)
    data["packing_id"] = identity_id(
        PackingIdentity.model_validate_json(json.dumps(identity))
    )
    directory = root / f"packing-{len(list(root.iterdir()))}"
    directory.mkdir()
    (directory / INPUTS_FILE).write_text(json.dumps(data), encoding="utf-8")
    return directory


def complete(directory: Path) -> Path:
    """Mark a packing directory complete, as the launcher will, and return it.

    Its `provenance.json` is the example's, with the packing's inputs and the
    checksum of its `packing.npz` (run-directory.md §4). The code, machine
    and timing it records are made up.
    """
    data = json.loads(PACKING_PROVENANCE.read_text(encoding="utf-8"))
    inputs = json.loads((directory / INPUTS_FILE).read_text(encoding="utf-8"))
    checksum = hashlib.sha256((directory / PACKING_FILE).read_bytes()).hexdigest()
    data |= {
        "packing_id": inputs["packing_id"],
        "inputs": inputs,
        "outputs": {PACKING_FILE: checksum},
    }
    (directory / PROVENANCE_FILE).write_text(json.dumps(data), encoding="utf-8")
    return directory


def run_directory(root: Path, packing: Path, **parts: dict[str, Any]) -> Path:
    """Write a run's inputs.json into a new folder of `root`, and return it.

    The run is the example's, `SEATED_AT_ONCE`, from `packing`, with each part
    of its identity named in `parts` updated; the run ID is recomputed to match
    (EXP-6).
    """
    data = json.loads(RUN.read_text(encoding="utf-8"))
    identity = data["identity"]
    identity["protocol"].update(SEATED_AT_ONCE)
    for part, values in parts.items():
        identity[part].update(values)
    found = json.loads((packing / INPUTS_FILE).read_text(encoding="utf-8"))
    identity["packing_id"] = found["packing_id"]
    run_id = identity_id(RunIdentity.model_validate_json(json.dumps(identity)))
    data["run_id"] = run_id
    directory = root / run_id
    directory.mkdir(parents=True)
    (directory / INPUTS_FILE).write_text(json.dumps(data), encoding="utf-8")
    return directory


def arrays(directory: Path) -> dict[str, np.ndarray[Any, Any]]:
    """Read a packing directory's packing.npz with NumPy alone (DATA-5)."""
    with np.load(directory / PACKING_FILE, allow_pickle=False) as loaded:
        return {name: loaded[name] for name in loaded.files}


def run_values() -> tuple[CpmValues, Numerics]:
    """Return the example run's material values and numerical settings."""
    identity = json.loads(RUN.read_text(encoding="utf-8"))["identity"]
    material = CpmValues.model_validate_json(json.dumps(identity["material"]))
    numerics = Numerics.model_validate_json(json.dumps(identity["numerics"]))
    return material, numerics
