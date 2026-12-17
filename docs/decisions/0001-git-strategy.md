# 0001. Git strategy: short-lived branches, squash-merged into main

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-17
- **Changes:** AGENT-1, QUAL-8; adds QUAL-12 (ROAD-3)

## Context

The project lead wants a clean `main`: every commit on it is a finished
unit, with its tests passing. Work also has to be saved often, since a
machine can crash mid-unit. Until now, AGENT-1 had the agent push to `main`
directly once the lead approved. That mixes work in progress with finished
work, and nothing checks CI before a change lands.

## Decision

- `main` changes only through pull requests, merged by squashing: one
  conventional commit per unit, with a linear history.
- Each unit has its own branch, cut from `main` and named
  `<milestone>/<unit>`, for example `m1/claude-md`. Work in progress is
  committed and pushed to it often. The branch is deleted after the merge.
- A pull request merges only after CI's full tier passes on it and the
  project lead approves. Its title becomes the commit message.
- Spec changes after `spec-v1` go through pull requests as well, with their
  decision records (ROAD-3).
- Tags: `spec-vN` for spec baselines, and `<paper>-<stage>` for paper
  releases (PAPER-9). There are no other long-lived branches.
- Enforcement: a `pre-push` hook in `tools/hooks/` refuses pushes to
  `main`. The documented one-time machine setup turns it on with
  `git config core.hooksPath tools/hooks`. Once `forge test` exists, a
  `pre-commit` hook in the same folder runs the quick tier (QUAL-5).

## Alternatives considered

- **Rebase-merge:** linear too, but `main` would carry every
  work-in-progress commit.
- **Pushing straight to `main` (the previous AGENT-1):** simplest, but
  unfinished work lands on `main`, and CI runs only after the fact.
- **GitHub Pro, so branch rules are enforced on the server:** stronger, but
  it costs money. On the Free plan, GitHub doesn't enforce branch rules on
  private repos (to confirm). We'll revisit when the repo goes public,
  where enforcement is free.
- **Git flow (`develop` and release branches):** too much ceremony for one
  person working with one agent.

## Consequences

- The hook can be bypassed (`git push --no-verify`), and it only works on
  machines where the setup was done. Discipline and review cover the rest.
- Each unit costs a pull request: a little overhead, but each one gives a
  place for review and a CI result.
- Squashing loses the work-in-progress history once merged. The pull
  request keeps it on GitHub.
- CI runs on branch pushes and on pull requests, so it uses more minutes
  (§10.5).
