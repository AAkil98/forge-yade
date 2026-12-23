# SPDX-License-Identifier: MIT
"""Settings every test shares.

Simulation tests use YADE, whose Python package only the yade launcher puts
on the path (env/README.md), and regression tests take minutes of it. Plain
pytest, as the quick tier runs it, leaves their folders out; the full tier
runs them inside YADE (§10.1).
"""

from __future__ import annotations

import importlib.util

collect_ignore: list[str] = (
    [] if importlib.util.find_spec("yade") else ["simulation", "regression"]
)
