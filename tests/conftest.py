# SPDX-License-Identifier: MIT
"""Settings every test shares.

Simulation tests use YADE, whose Python package only the yade launcher puts
on the path (env/README.md), and regression tests take minutes of it. Plain
pytest, as the quick tier runs it, leaves their folders out; the full tier
runs them inside YADE (§10.1).
"""

from __future__ import annotations

import importlib.util
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import pytest

collect_ignore: list[str] = (
    [] if importlib.util.find_spec("yade") else ["simulation", "regression"]
)


def pytest_addoption(parser: pytest.Parser) -> None:
    """Add --part, with which forge test shares the tests out (cli.plain_tests)."""
    parser.addoption("--part", metavar="I/N", help="run part I of N, from 0")


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    """Keep this part's tests: every N-th, so that slow files are shared out.

    They're sorted first, so that every part counts them in the same order and
    no test falls between two.
    """
    if part := config.getoption("--part"):
        index, parts = map(int, part.split("/"))
        items[:] = sorted(items, key=lambda item: item.nodeid)[index::parts]
