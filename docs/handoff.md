# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-17, by Claude (session ended normally)
- **main:** f14f278 (#1, decision 0001) · **spec:** spec-v1 (ed0c732)
- **Milestone:** M1. Purpose and architecture gates passed (`spec-v1`); now
  building
- **In flight:** branch `m1/claude-md`, with its pull request: `CLAUDE.md`,
  the spec checker in `tools/`, decision 0002 (AGENT-2) and this file
- **Waiting on the lead:** merging that pull request
- **Next:** the host and run-directory contracts (`docs/interfaces/host.md`,
  `run-directory.md`, §5.5), then the `forge` script (ARCH-7, ENV-9)

## Since the last handoff (what git doesn't show)

This is the first handoff. It covers the sessions that wrote the spec.

- The spec was written one section per turn, then put through the M1
  purpose and architecture gates in 7 units. An independent read-only
  review found 25 issues, all fixed before `spec-v1` (commits db55793 to
  9629304).
- R3 (REPRO-6) is an equivalence test, averaged over variations, with a
  default margin of 2%. Requiring each variation to pass on its own was
  rejected: with 15 comparisons, it would need about 75 runs per set. The
  2% margin costs about 40 runs per set at 3% scatter, so revisit it at M4
  (§3.7, RISK-8).
- Git: squash-merged pull requests only, enforced by a local pre-push hook,
  not GitHub Pro (decision 0001). Run
  `git config core.hooksPath tools/hooks` on each new clone.
- Gotchas:
  - YADE logs a random server cookie even with `-n -x`, so logs are left
    out of output checksums (REPRO-4).
  - `realPeriod` engines fire on wall-clock time; use `iterPeriod`.
  - Only `-j1` runs repeat bit for bit.
- Leftovers on the Mac: the 3 GB Docker image `forge-yade-spike:ubuntu26.04`
  from the YADE spike. Remove it once the real environment image exists.
- The spec checker's master copy lives in the private knowledge base
  (`recipes/check_spec.py`); `tools/check_spec.py` is this repo's copy.
