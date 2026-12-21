# SPDX-License-Identifier: MIT
"""Analysis: metrics computed from curves, and a study's results (DATA-7).

`metrics` computes each loading type's metrics from a curve, the same way
for simulated and lab curves (CAL-2). `results` turns a study's complete
runs into its results folder, with what they were computed from (decision
0013). Analysis runs no simulation, so results can be rebuilt from runs at
any time. Its code and the results schema make up the analysis code's
fingerprint, which results record.
"""
