# 0005. The first environment, and CI on arm64

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-18
- **Changes:** pins the first environment (ENV-4, ENV-5); amends QUAL-8's
  Choice, §10.5 and §13; adds ENV-12 (ROAD-3)

## Context

ENV-4 makes every change of environment a recorded decision, the first one
included. The images were built by the `images` workflow (PR #9, run
50327201524), from the definitions merged in PRs #6 and #8. That run was
also the first on GitHub's arm64 runners, which §10.5 asked about.

## Decision 1: the first environment

- **Contents:**
  - Ubuntu 26.04, base image pinned by digest;
  - every Ubuntu package from the snapshot archive at `20261217T000000Z`,
    including YADE 2026.1.0-3build1, NumPy 2.3.5 and typing-extensions
    4.15.0;
  - pydantic 2.13.5, pydantic-core 2.46.5, annotated-types 0.8.0 and
    typing-inspection 0.4.5, from the hash-locked file.
- **Environment IDs:** amd64 `sha256:96f34fb6…` and arm64 `sha256:09e02f6…`;
  `env/images.lock` holds the full digests.
- **The dev image** on each, with pytest 9.2.0, Ruff 0.17.8, mypy 2.5.0,
  import-linter 2.18, ShellCheck 0.11.0 and gitleaks 8.30.1.
- **TeX:** upstream `texlive/texlive`, TeX Live 2026.
- **Which environment tier ran.** On both architectures, in CI:
  - YADE's own tests;
  - the marker files;
  - no forge code in the image;
  - the dev tools run, and replace none of the image's packages.

  The rest of the tier (§10.1) doesn't exist yet: the full tier needs
  `forge test` and its tests, and the benchmark (ENV-8) needs the first
  studies. Both run on this environment once they exist, before M1's gate.
  If either fails, the fix is a new environment, with its own record.

## Decision 2: CI runs natively on arm64

- The run built and tested both architectures natively: about 8 minutes
  per architecture without cache, under 2 with it.
- So QUAL-8's Choice drops the Mac's arm64 tiers: CI runs every tier on
  both architectures.
- §10.5's question is answered and removed, along with its row in §13.

## Decision 3: which images the registry keeps (ENV-12)

- An image whose digest has ever been pinned in `env/images.lock` on
  `main` is never deleted. Studies keep their environment (ENV-4), and their
  runs record its ID, so every pinned environment must stay pullable.
- Candidates that were never pinned are deleted after 30 days, unless an
  open pull request pins them. Every change to an image's definition pushes
  new candidates, and most are never pinned.
- A scheduled workflow does the deleting, and logs each deletion. Its first
  runs only list what they would delete, until the project lead has seen
  the list. Until it exists, nothing is deleted.

## Alternatives considered

- **Wait for the full tier and the benchmark before pinning:** keeps the
  environment tier whole, but `forge test` needs pinned images to run in.
- **Keep the Mac's arm64 tiers as well as CI:** a second check on real
  Apple hardware, but it would run by hand, on one machine, and leave no
  record in CI.
- **Never delete candidates:** public packages cost nothing to store, and
  nothing is ever lost. But most versions in the registry would be dead
  candidates, which makes the pinned ones harder to find and check.

## Consequences

- Runs can start: every run records its environment ID (ENV-9).
- A rebuild from the same definition gives new digests: file times, apt's
  logs and Python's compiled files differ. Only the pinned images are the
  environment, which is why machines pull and never build (ENV-5).
- Any change to an image's definition produces candidates that differ from
  the pins. Pinning them needs a new record.
- The Mac stays the arm64 machine for the integration tier (Docker Desktop
  and Podman, §10.1). CI doesn't cover that.
