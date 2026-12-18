# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-18, by Claude (session ended normally)
- **main:** f0659d7 (#12, the image pruning) · **spec:** spec-v1 (ed0c732),
  amended since by decisions 0003 to 0006
- **Milestone:** M1, building. Done: both interface contracts, the images
  (environment, dev, TeX) and their CI, the first environment pinned
  (decision 0005), the code checks and their CI (decision 0006), the
  pruning of unpinned images (ENV-12)
- **In flight:** this branch, `m1/session-close`: this handoff and the
  session's lessons (`env/README.md`, the pruning workflow's header)
- **Waiting on the lead:**
  - merging this branch's pull request;
  - whether `CLAUDE.md`'s spec-checker command should add `tools/ci`
    (`--tests tests tools/ci`), so QUAL-7's citation in `checks.sh` counts;
  - whether to remove the 3 GB spike image `forge-yade-spike:ubuntu26.04`
    from the Mac, now that the real environment image exists;
  - around 2027-01-17, when the first candidates turn 30 days old: one more
    dry-run report, then a one-line PR so the weekly run deletes
- **Next:** the `forge` entry script (ARCH-7, ENV-9) to the host contract,
  with script tests against a stand-in runtime. Then `forge test`, which
  replaces `tools/ci/checks.sh`, and runs tests that use YADE inside the
  `yade` launcher (see `env/README.md`)

## Since the last handoff (what git doesn't show)

- **The repo and its images are public** (decision 0003). The lead accepted
  that commit metadata shows their personal email; the history wasn't
  rewritten. The lead switched the visibility and the two GHCR packages
  themselves.
- **Lessons stay in the repo**, next to what they explain (decision 0004).
  The knowledge base only gets lessons that apply across projects, and only
  after asking. Nothing from this session has been proposed for it yet.
- **Units end with a report before any commit.** The lead stopped a commit
  that came before its report: report what changed and was verified, wait
  for "commit", then commit, push and open the PR.
- **The snapshot server is slow and flaky.** The first environment build
  took 1 h 34 min and failed on 503s; apt now retries, and downloads are
  cached. With a warm cache, CI builds take about 2 minutes.
- **The first environment was pinned on a partial environment tier**
  (decision 0005): the full tier and the benchmark (ENV-8) must run on it
  before M1's gate. If either fails, the fix is a new environment.
- **Approaches dropped:**
  - a venv for forge's Python packages in the environment image: YADE
    starts the system Python, so they go on `PYTHONPATH` instead;
  - Ubuntu's gitleaks (8.16, from 2023): upstream 8.30.1, checked by
    SHA-256;
  - pydantic 2.14: it needs a newer typing-extensions than Ubuntu's, so
    2.13.5 is locked against Ubuntu's versions (`ubuntu.txt`);
  - waiting 30 days to learn whether the token can delete images: a
    self-test on a throwaway version settled it on the first run.
- **`check_spec.py` was refactored** to pass the code checks; its output is
  unchanged. The master copy in the knowledge base is now behind; porting
  the refactor there is the lead's call.
- **Leftovers on the Mac:** `forge-yade-spike:ubuntu26.04` (3 GB, see
  above), and local builds `forge-yade-environment:dev` and
  `forge-yade-dev:dev` (about 7 GB together), which `env/README.md`'s build
  commands recreate when needed.
- Still true from before: run `git config core.hooksPath tools/hooks` on
  each new clone; only `-j1` runs repeat bit for bit; YADE logs carry a
  random cookie, so logs stay out of output checksums; use `iterPeriod`,
  not `realPeriod`.
