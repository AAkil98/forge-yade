# 0003. Make the repo and its images public

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-17
- **Changes:** SCOPE-1, ENV-5, ENV-9, PAPER-9, §5.1, §10.5 (ROAD-3)

## Context

SCOPE-1 planned for the repo to become public "later", and required
everything committed to be publishable from the start. Building the images
(ENV-1, ENV-3) showed the cost of staying private. GitHub's arm64 runners are
free only for public repos, so arm64 images would be built under emulation,
which is slow. CI minutes are capped at 2,000 a month. And every collaborator
or reviewer would need a registry login to pull the images.

## Decision

- The repo becomes public now. So do its images on the GitHub Container
  Registry.
- Before the switch, the history was reviewed (SCOPE-1's verification):
  - gitleaks scanned all 31 commits and found no leaks;
  - a read-through of every version of every file found no secrets, no
    restricted data and no machine-specific paths.
- Commit metadata carries the project lead's personal email address. The
  project lead accepted that it becomes public; the history isn't
  rewritten.
- Code is under the MIT license (`LICENSE`). Data and exhibits are under
  CC BY 4.0, unless a journal's agreement requires otherwise (PAPER-12).
- The project lead switches the visibility on GitHub. The agent doesn't
  (AGENT-1).

## Alternatives considered

- **Stay private until the first paper:** keeps research directions out of
  sight. It costs slow emulated arm64 builds, capped CI minutes, and a
  registry login for every reader.
- **Rewrite the history first, with a no-reply address:** keeps the email
  private. It changes every commit hash, `spec-v1` included. The project
  lead declined it.
- **Make the images public but not the repo:** helps reviewers pull
  images, but not with arm64 runners or CI minutes.

## Consequences

- Research directions, including a possible new contact model for cellular
  concrete, are visible to anyone. Going public can't really be undone, since
  forks and caches remain.
- SCOPE-1's rules matter more: every commit is published as soon as it's
  pushed. The secrets check in the code checks (QUAL-7) guards every
  commit.
- §10.5's question changes: arm64 runners and CI minutes should now be free,
  to confirm when the image workflow runs (M1).
- GitHub's server-side branch rules are now free too. Whether they replace
  or back up the local pre-push hook (decision 0001) is a separate decision.
- PAPER-9 keeps uploading through Zenodo's API. Zenodo's GitHub integration
  now works for us, but it publishes as soon as a release is made, before
  the fresh-machine test can run.
