# SPDX-License-Identifier: MIT
"""What the simulation tests start from: the examples in tests/examples/.

The example packing is put in a 20 mm cube instead of 50 mm, so that each
packing takes about a second: about 70 spheres. Its values are made up
(decision 0009 has the spike's).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np

from forge_yade.schemas.catalog import CpmValues
from forge_yade.schemas.ids import identity_id
from forge_yade.schemas.run_directory import PackingIdentity
from forge_yade.schemas.study import Numerics
from forge_yade.sim.packing import INPUTS, OUTPUT

EXAMPLES = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"
PACKING = EXAMPLES / "packing" / INPUTS
RUN = EXAMPLES / "complete-run" / "inputs.json"
BOX = 0.02


def packing_directory(root: Path, seed: int = 1, **method: float) -> Path:
    """Write a packing's inputs.json into a new folder of `root`, and return it.

    The recipe is the example's in a smaller box, with `method`'s settings
    changed; the packing ID is recomputed to match (EXP-8).
    """
    data = json.loads(PACKING.read_text(encoding="utf-8"))
    identity = data["identity"]
    identity["seed"] = seed
    identity["recipe"]["shape"]["dimensions"] = [BOX, BOX, BOX]
    identity["recipe"]["method"].update(method)
    data["packing_id"] = identity_id(
        PackingIdentity.model_validate_json(json.dumps(identity))
    )
    directory = root / f"packing-{len(list(root.iterdir()))}"
    directory.mkdir()
    (directory / INPUTS).write_text(json.dumps(data), encoding="utf-8")
    return directory


def arrays(directory: Path) -> dict[str, np.ndarray[Any, Any]]:
    """Read a packing directory's packing.npz with NumPy alone (DATA-5)."""
    with np.load(directory / OUTPUT, allow_pickle=False) as loaded:
        return {name: loaded[name] for name in loaded.files}


def run_values() -> tuple[CpmValues, Numerics]:
    """Return the example run's material values and numerical settings."""
    identity = json.loads(RUN.read_text(encoding="utf-8"))["identity"]
    material = CpmValues.model_validate_json(json.dumps(identity["material"]))
    numerics = Numerics.model_validate_json(json.dumps(identity["numerics"]))
    return material, numerics
