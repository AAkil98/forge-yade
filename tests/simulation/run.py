# SPDX-License-Identifier: MIT
"""Run tests that use YADE, in it: `yade -j1 -n -x tests/simulation/run.py [tests]`.

`forge test` starts it in the full tier, from the repo's root, with the test
tools on YADE's path (cli.simulation_tests): once for each file of simulation
tests, then for the regression tests, which take minutes. Without arguments it
runs them all. It exits with pytest's status, so a failing test fails the tier.
"""

from __future__ import annotations

import sys

import pytest

sys.exit(pytest.main(sys.argv[1:] or ["tests/simulation", "tests/regression"]))
