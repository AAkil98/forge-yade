# SPDX-License-Identifier: MIT
"""Publishing: checking papers, and later their archives and releases (§9).

`check` finds a paper's exhibits that are stale or were edited by hand, and
`numbers` the numbers with units typed into its manuscript, which may be
copied results (PAPER-8). Neither counts in the exhibit code's fingerprint,
so changing how papers are checked makes no exhibit stale.
"""
