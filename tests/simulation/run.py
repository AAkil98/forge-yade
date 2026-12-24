# SPDX-License-Identifier: MIT
"""Run the tests that use YADE, in it: `yade -j1 -n -x tests/simulation/run.py`.

`forge test` starts it in the full tier, from the repo's root, with the test
tools on YADE's path (cli.simulation_tests). It runs the simulation tests,
then the regression tests, which take minutes. It exits with pytest's status,
so a failing test fails the tier.
"""

from __future__ import annotations

import sys

import pytest

sys.exit(pytest.main(["tests/simulation", "tests/regression"]))
