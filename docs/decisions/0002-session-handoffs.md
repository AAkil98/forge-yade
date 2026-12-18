# 0002. Session handoffs: one handoff file, opening and closing ceremonies

- **Status:** accepted (merging this record is the approval); closing
  step 3 amended by 0004
- **Date:** 2026-12-17
- **Changes:** adds AGENT-2 (ROAD-3)

## Context

AI agents build forge-yade over many sessions, with context that ends,
compacts or crashes. Git keeps what changed and when. It doesn't keep what's
in flight, what waits on the project lead, decisions taken in conversation,
or approaches tried and dropped. Without that, each new session rebuilds its
context from scratch, and some of it is lost for good. A tool's automatic
summary of a long session isn't reliable enough to be the record.

## Decision

- `docs/handoff.md` holds the project's state between sessions. It's
  rewritten at each close, and its git history is the session log. It
  records:
  - `main` and the latest spec tag, by hash;
  - the milestone, the work in flight (branch and hash, pull request), what
    waits on the project lead, and the next step;
  - only what git doesn't show: decisions taken in conversation and what
    they rule out, approaches dropped and why, surprises.
- **Opening ceremony**, read-only, at the start of every session:
  1. read `CLAUDE.md` and `docs/handoff.md`;
  2. check the handoff against the repo: fetch, status, branches, open pull
     requests, and the commits on `main` since the handoff's hash. Anything
     that changed outside a session is flagged, not assumed;
  3. run the quick checks;
  4. report briefly where things stand, any drift found, and the proposed
     next unit; then wait for approval.
- **Closing ceremony**, when the project lead asks or the agent proposes it:
  1. leave no uncommitted work: finish the unit, or park it as a pushed
     work-in-progress commit on its branch;
  2. rewrite the handoff with the hashes as they are then;
  3. document the session's lessons in the repo, next to what they
     explain; propose copying to the knowledge base those that apply across
     projects (decision 0004);
  4. push, and end with a short message giving the hashes and the next step.
- **Mid-session handoffs** (context about to compact, or another agent
  taking over) follow the closing ceremony.
- The handoff travels on the active unit branch and merges with its pull
  request (decision 0001). `main` holds the last merged state; an open
  branch holds the latest.

## Alternatives considered

- **One file per session** (`docs/sessions/<date>.md`): reads as a diary,
  but grows without limit and repeats git's history.
- **The agent tool's own memory, or its conversation summaries:** kept on
  one machine, outside the repo, and not reviewed. The project must carry
  on from any machine.
- **Reusable `/open-session` and `/close-session` skills now:** premature.
  We'll move the ceremonies into skills shared across projects once they've
  proven themselves here.

## Consequences

- Each session starts with a short, read-only check, and ends with a
  handoff commit.
- Drift (commits made outside a session, a lost branch) surfaces at the
  next opening instead of later.
- The handoff is only as good as its last rewrite, so the closing
  ceremony mustn't be skipped, even when a session ends abruptly: a crash
  is caught at the next opening by the drift check.
