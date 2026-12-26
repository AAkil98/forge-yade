# SPDX-License-Identifier: MIT
"""Regression tests: reference studies still give their reference values (QUAL-3).

Each folder here is named after a study in studies/, and holds the results
that `forge results` computed from its runs on the Mac, committed as they
were. The study runs again into a new data store, and its key metrics must
agree with those results within the study's margins (REPRO-6).

On arm64 unchanged code repeats the reference's runs bit for bit; on amd64
the same seeds give other values, as different as another set of replicates
(decision 0021). So `forge compare`'s refusal to compare a run with itself
doesn't apply here: repeating the same runs is the point.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from forge_yade.analysis.comparison import compare_metrics, margins
from forge_yade.analysis.results import results_metrics, run_metrics
from forge_yade.cli import comparison_table, planned_study
from forge_yade.config.study import load_study
from forge_yade.orchestration.claims import Heartbeat
from forge_yade.orchestration.launch import Launcher, Options, run_study
from forge_yade.orchestration.plan import make_plan
from forge_yade.provenance.records import machine
from forge_yade.store.layout import init_store

REFERENCES = Path(__file__).resolve().parent
REPO = REFERENCES.parents[1]
ENVIRONMENT = "sha256:" + "3" * 64
"""Made up: the runs' records name it, and nothing here reads it."""

STUDIES = ["m1-regression"]


@pytest.mark.req("QUAL-3", "REPRO-6", "APP-38")
@pytest.mark.parametrize("name", STUDIES)
def test_a_reference_study_still_gives_its_reference_values(
    name: str, tmp_path: Path
) -> None:
    """Every run completes, and every key metric agrees within its margin."""
    store = tmp_path / "store"
    store.mkdir()
    init_store(store, "the test's store")
    study = load_study(REPO, name)
    plan = make_plan(study, store, ENVIRONMENT)
    with Heartbeat() as heartbeat:
        launcher = Launcher(store, REPO, machine(), heartbeat)
        launched = run_study(plan, launcher, Options(jobs=os.cpu_count() or 1))
    assert {found.state for found in launched} == {"complete"}
    planned = planned_study(study, plan)
    _, reference = results_metrics(REFERENCES / name, name)
    margin = margins(study.config.study, planned.kind)
    compared = compare_metrics(run_metrics(store, planned), reference, margin)
    # pytest shows this only if the test fails.
    print(comparison_table(compared))
    assert [found.metric for found in compared if found.verdict == "agrees"] == [
        *margin
    ]
