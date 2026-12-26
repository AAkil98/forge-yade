# SPDX-License-Identifier: MIT
"""Analysis: a study's results, and how they compare (DATA-7).

Each kind of test computes its results from a curve in its plugin, the same
way for simulated and lab curves (CAL-2, decision 0031). `results` turns a
study's complete runs into its results folder, with what they were computed
from (decision 0013). Analysis runs no simulation, so results can be rebuilt
from runs at any time. Its code, the results schema and the plugin's
`results.py` make up the analysis code's fingerprint, which results record.
"""
