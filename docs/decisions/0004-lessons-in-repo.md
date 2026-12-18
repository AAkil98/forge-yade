# 0004. Lessons about the project live in the repo

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-18
- **Changes:** AGENT-2, the closing ceremony of decision 0002 (ROAD-3)

## Context

Decision 0002's closing ceremony captures "reusable lessons in the knowledge
base", the project lead's private repo of notes. Building the environment
image turned up lessons that only make sense in this project: the snapshot
archive's bootstrap, packages that shadow Ubuntu's, a slow snapshot server.
Kept in a private repo, they'd be invisible to collaborators and readers of
this public repo, and lost to anyone who reproduces the project without it.

## Decision

- A lesson about this project is written in the repo, next to what it
  explains: the README of the folder concerned (as `env/README.md`'s
  "Pitfalls"), a code comment, or a decision record when it changes a choice.
- Only lessons that apply across projects may also go to the knowledge base,
  and only after the project lead agrees.
- Closing ceremony, step 3 becomes: "document the session's lessons in the
  repo, next to what they explain; propose copying to the knowledge base
  those that apply across projects". It is done before the handoff, and
  mid-session handoffs no longer skip it.

## Alternatives considered

- **Keep the knowledge base as the home for lessons:** one place for all
  projects, but private, and apart from the code it describes.
- **A single lessons file in the repo (`docs/lessons.md`):** easy to find,
  but far from the code, so it goes stale when the code changes.

## Consequences

- The repo is self-contained: what was learned building it travels with it,
  including into the archive of each paper.
- A lesson next to its code is updated or deleted with that code, in the
  same pull request.
- `tools/check_spec.py` keeps its master copy in the knowledge base, since
  the checker serves every project.
