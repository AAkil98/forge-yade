# SPDX-License-Identifier: MIT
"""Exhibits: the figures and values a paper shows, built by code (PAPER-1).

Each paper's `exhibits.py` says which exhibits it has, and calls the
builders in `builders`, which every paper shares. `build` runs that script
and writes `papers/<paper>/exhibits/` with what each exhibit was built from
(REPRO-8). `styles/` has one Matplotlib style file per journal, which holds
every size, font and color (PAPER-3). Tables come when a paper needs one.
"""
