# SPDX-License-Identifier: MIT
"""Loading and checking the configs people write: catalog entries and studies.

Every file is checked against its schema before anything runs, and a study
is checked once resolved too: its catalog names looked up and its values
set, for every variation (EXP-1, ARCH-5). Turning variations into runs is
orchestration's job (EXP-3 to EXP-8).
"""
