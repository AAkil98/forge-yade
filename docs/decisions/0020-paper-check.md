# 0020. `forge paper check` needs no data store

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-22
- **Changes:** the host contract, `docs/interfaces/host.md`: `forge paper
  check` gets no data store. Nothing in the spec

## Context

PAPER-8 says what `forge paper check` reports: exhibits that are stale or were
edited by hand, and numbers with units typed into the manuscript. It leaves
open what the check compares exhibits with, when it runs, and which numbers it
may leave out. The lead chose all three in conversation on 2026-12-22.

## Decision

1. **Staleness is computed from the repo alone.** A run's ID follows from the
   study's configs, the simulation code's fingerprint and the environment
   (EXP-6), and a results ID from the runs' and the analysis code's (decision
   0013). The check works them out and compares them with those the exhibits
   record. So `forge paper check` gets no data store, and needs no
   `forge.local.env`.
2. **It uses the environment that the exhibits record,** not the one pinned
   now. A study that has run keeps its environment (ENV-4), and exhibits
   built on arm64 can then be checked on amd64.
3. **A figure is current when its runs are all those of the variations it
   shows.** A replicate added to one of them makes it stale.
4. **It runs on demand, at milestone gates and before releases (PAPER-9), not
   on every push.** Committed exhibits are built from `main` (decision 0018),
   so a pull request that changes the simulation or analysis code can't bring
   fresh ones.
5. **Lengths that lay out the page aren't reported,** such as
   `\includegraphics[width=80mm]` or `\vspace{3mm}`; neither are TeX's own
   units. Every other number with a unit is, unless `paper.toml` allows it.
   An allowed number that the manuscript no longer has is reported too.

## Alternatives considered

- **Comparing with the data store:** could also find that the store has
  changed, but complete runs and results never change (DATA-3), and only the
  machine that has the store could check a paper.
- **A check in CI on every push:** would find stale exhibits at once, but
  would block every change to the simulation or analysis code (point 4).
- **Rebuilding the exhibits and comparing files:** finds only differences that
  show. But it needs the store, and calls exhibits current when their inputs
  changed without a visible effect.
- **Reporting every length:** simpler, but each figure's width would need a
  line in `paper.toml`, and a long list hides the entries that matter.

## Consequences

- After a change to the simulation, analysis or exhibit code merges, the
  papers' exhibits stay stale on `main` until someone rebuilds them. Nothing
  shows it until the check runs.
- The check doesn't show that the data store still holds what the exhibits
  cite. `forge paper build` does.
- The checker lives in `publishing/`, outside the exhibit code's fingerprint,
  so changing it makes no exhibit stale.
- Finding numbers in LaTeX by pattern isn't exact. It can miss an unusual way
  of writing one, so it supports a careful reading and doesn't replace it.
