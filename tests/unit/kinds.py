# SPDX-License-Identifier: MIT
"""Kinds of test for the unit tests: forge's own, copies of it, and made-up ones."""

from __future__ import annotations

import shutil
from pathlib import Path

from forge_yade.config.catalog import Catalog
from forge_yade.config.plugins import TESTS

REPO = Path(__file__).resolve().parents[2]
KIND = "uniaxial-compression"
COMPRESSION = Catalog(REPO).kind_of_test(KIND)
"""forge's own compression test."""

BENDING = REPO / "tests/examples/test-plugins/1/three-point-bending/test.toml"
"""The description of a test that forge doesn't have, with made-up values."""

LOADING = """\
def load(omega, settings, run):
    run.record(deflection=0.0, force=0.0)
"""
RESULTS = """\
def results(curve, settings, specimen):
    width, depth, _ = specimen["dimensions"]
    return {"bending_strength": max(curve["force"]) * settings["span"] / width}
"""


def copy_compression(root: Path) -> Path:
    """Copy forge's compression into a project's folder, for a test to change."""
    folder = root / TESTS / KIND
    shutil.copytree(
        COMPRESSION.folder, folder, ignore=shutil.ignore_patterns("__pycache__")
    )
    return folder


def write_bending(
    root: Path, loading: str = LOADING, results: str = RESULTS, about: str | None = None
) -> Path:
    """Write a plugin of a made-up bending test into a project's folder."""
    folder = root / TESTS / "three-point-bending"
    folder.mkdir(parents=True)
    (folder / "test.toml").write_text(about or BENDING.read_text(encoding="utf-8"))
    (folder / "loading.py").write_text(loading)
    (folder / "results.py").write_text(results)
    return folder
