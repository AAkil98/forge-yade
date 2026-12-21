# 0015. Analysis and the command line may import provenance

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-21
- **Changes:** the spec's dependency diagram (§5.2), which ARCH-9 refers
  to: two new arrows, `analysis → provenance` and `cli → provenance`.
  ARCH-9's text and verification are unchanged. The import rules are now
  checked, as ARCH-9 says, by import-linter contracts in `pyproject.toml`
  and a unit test (ROAD-3)

## Context

ARCH-9 says components import each other only along the diagram's arrows,
and that a unit test checks it, with import-linter. That check had not
been written. Writing it found two gaps between the diagram and what the
code does or needs:

- `cli.py` imports `provenance.records.machine`, to give `forge run`'s
  launcher the machine it records in each run's provenance (decision
  0012). The diagram has no `cli → provenance` arrow.
- DATA-7 says `forge results` writes results "with a provenance record
  like an exhibit's", and decision 0013 that the record holds the commit
  and the analysis code's fingerprint. The provenance component computes
  both, but the diagram gives analysis no arrow to it, while it gives one
  to exhibits for the same need.

The lead chose, in conversation on 2026-12-21, to add both arrows rather
than move `machine()` behind orchestration.

## Decision

1. The diagram gains `analysis → provenance`: analysis writes its results'
   provenance record as exhibits write theirs, with the commit and
   fingerprint from `provenance/`.
2. The diagram gains `cli → provenance`. The command line already reaches
   every other component but `sim/`; this makes its existing import
   legal.
3. The import rules are import-linter contracts in `pyproject.toml`, one
   for each component that exists:
   - **ARCH-9:** each component may import only what its arrows reach,
     plus `schemas/`, which imports no other component. Imports through
     another component, such as `cli → orchestration → store`, are along
     arrows already, so the contracts check direct imports only.
   - **ARCH-1:** no component but `sim/` imports YADE, directly or not.
   - **ARCH-4:** packing generation, test protocols and the recorders
     import no contact model. The recorders count as the protocol's
     measurements; metrics live in `analysis/`, which can't import `sim/`.

   The unit test runs the contracts, checks that they say exactly what the
   diagram says, and checks, on a copy of the package with an import that
   breaks each rule, that the contracts find every break. A component gets
   its contract when it's created; until then the test skips it.

## Alternatives considered

- **Moving `machine()` behind orchestration:** keeps the diagram as it
  was, at the cost of an orchestration function that only passes
  provenance's value on. The command line is the composition root, so an
  arrow to provenance hides nothing.
- **Writing results' provenance in `store/`, which may import
  provenance:** keeps the diagram, but puts analysis's record, and the
  fingerprint of the analysis code, in the component that lays out the
  store. Exhibits write their own record; results should too.
- **Contracts that forbid indirect imports as well:** would forbid
  `cli → orchestration → provenance`, which follows arrows.

## Consequences

- `analysis/`, created next, imports `store/`, `provenance/` and
  `schemas/`, and nothing else.
- A new component, or a new arrow, now needs its contract changed in the
  same change; the unit test fails until the contracts and the diagram
  agree.
