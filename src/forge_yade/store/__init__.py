# SPDX-License-Identifier: MIT
"""Data stores: the folders outside git where packings, runs and results live.

A folder is a store only once `forge store init` has made it one, and forge
writes to no other (DATA-15, docs/interfaces/data-store.md). The states of
its run and packing directories are read from the directories alone
(docs/interfaces/run-directory.md). The run index, lab data imports,
pulling, pushing and cleaning come later (§7).
"""
