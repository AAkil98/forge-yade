# SPDX-License-Identifier: MIT
"""Data stores made for the tests, with complete runs and made-up curves.

Runs are left complete as a launcher would leave them, from the version-1
example in tests/examples/run-directory/1/, with a `series.csv` the test
gives.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from forge_yade.schemas.run_directory import PackingInputs, RunInputs

V1 = Path(__file__).resolve().parents[1] / "examples" / "run-directory" / "1"


def complete_run(store: Path, inputs: RunInputs, series: bytes) -> None:
    """Leave a run's directory complete, with this `series.csv`."""
    directory = store / "runs" / inputs.run_id
    directory.mkdir(parents=True)
    record: dict[str, Any] = json.loads(
        (V1 / "complete-run/provenance.json").read_text(encoding="utf-8")
    )
    record["run_id"] = inputs.run_id
    record["inputs"] = inputs.model_dump(mode="json")
    record["packing"]["packing_id"] = inputs.identity.packing_id
    record["outputs"] = {"series.csv": hashlib.sha256(series).hexdigest()}
    (directory / "inputs.json").write_text(json.dumps(record["inputs"]))
    (directory / "series.csv").write_bytes(series)
    (directory / "provenance.json").write_text(json.dumps(record))


def complete_packing(store: Path, inputs: PackingInputs) -> None:
    """Leave a packing's directory complete, with made-up arrays."""
    directory = store / "packings" / inputs.packing_id
    directory.mkdir(parents=True)
    arrays = b"made-up arrays"
    record: dict[str, Any] = json.loads(
        (V1 / "packing/provenance.json").read_text(encoding="utf-8")
    )
    record["packing_id"] = inputs.packing_id
    record["inputs"] = inputs.model_dump(mode="json")
    record["outputs"] = {"packing.npz": hashlib.sha256(arrays).hexdigest()}
    (directory / "inputs.json").write_text(json.dumps(record["inputs"]))
    (directory / "packing.npz").write_bytes(arrays)
    (directory / "provenance.json").write_text(json.dumps(record))


def series(peak: float, modulus: float, rows: int = 200) -> bytes:
    """Return a `series.csv` that rises at `modulus` to `peak`, then softens.

    Signs are as YADE records them: negative in compression. The curve
    softens back to half its peak, at twice the rising slope.
    """
    at = peak / modulus
    strains = [at * row / rows for row in range(rows + 1)]
    stresses = [modulus * strain for strain in strains]
    for row in range(1, rows // 4 + 1):
        strain = at + at * row / rows
        strains.append(strain)
        stresses.append(peak - 2 * modulus * (strain - at))
    lines = ["step,time,axial_strain,axial_stress"]
    for row, (strain, stress) in enumerate(zip(strains, stresses, strict=True)):
        lines.append(f"{100 * row},{row * 1e-5!r},{-strain!r},{-stress!r}")
    return ("\n".join(lines) + "\n").encode()
