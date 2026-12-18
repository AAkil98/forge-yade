#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fail the image build if a locked package shadows one that Ubuntu installed.

forge's locked packages live in their own folder on PYTHONPATH (ENV-1), which
Python searches before the system's packages. A package in both places would
silently replace the version that YADE and the rest of the system use.
"""

import pathlib
import sys
from importlib.metadata import distributions


def names(path: str) -> set[str]:
    """Return the normalized names of the distributions installed in `path`."""
    return {
        d.metadata["Name"].lower().replace("_", "-") for d in distributions(path=[path])
    }


def main() -> int:
    """Compare the locked folder (argv[1]) with the system folders (the rest)."""
    locked = names(sys.argv[1])
    system = set()
    for folder in sys.argv[2:]:
        if pathlib.Path(folder).is_dir():
            system |= names(folder)
    overlap = sorted(locked & system)
    if overlap:
        print(f"locked packages shadow system ones: {', '.join(overlap)}")
        return 1
    print(f"no overlap: {len(locked)} locked packages, {len(system)} system ones")
    return 0


if __name__ == "__main__":
    sys.exit(main())
