# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-18, by Claude (session ended normally, after #14
  merged)
- **main:** 0bf4020 (#14, the `forge` script and decision 0007). This
  handoff's own pull request merges on top of it · **spec:** spec-v1
  (ed0c732), amended since by decisions 0003 to 0006. Decision 0007 amends
  the host contract, not the spec
- **Milestone:** M1, building. Done: both interface contracts, the images
  (environment, dev, TeX) and their CI, the first environment pinned
  (decision 0005), the code checks and their CI (decision 0006), the
  pruning of unpinned images (ENV-12), the host contract's gaps closed
  (decision 0007) and the `forge` entry script with its script tests (#14)
- **In flight:** this branch, `m1/handoff-after-merge`, and its pull
  request: this handoff only
- **Waiting on the lead:**
  - merging this branch's pull request;
  - whether `CLAUDE.md`'s closing step 2 should say that the handoff names
    only `main`'s commits, tags and pull-request numbers: branch commits
    don't survive the squash merge, and AGENT-2's planned code check wants
    every hash in the handoff to exist in the repo;
  - still open from earlier sessions: whether `CLAUDE.md`'s spec-checker
    command should add `tools/ci`, so QUAL-7's citation in `checks.sh`
    counts; whether to remove the 3 GB spike image
    `forge-yade-spike:ubuntu26.04`;
  - around 2027-01-17, when the first candidates turn 30 days old: one more
    dry-run report, then a one-line PR so the weekly run deletes
- **Next:**
  1. Podman, postponed by the lead from #14: its VM exists
     (`podman-machine-default`, libkrun, never started). Run
     `podman machine start`, check `podman info` (arm64, rootless), then
     run the probe from #14's description through `./forge test` and
     `./forge plan` with `FORGE_RUNTIME=podman` (`host.md` §7, item 4).
     Podman downloads both pinned images into its own storage, about 3 GB
     each.
  2. The package's first unit: `src/forge_yade/` with `__main__.py` (decision
     0007) and `cli.py`, then `forge test`, which replaces
     `tools/ci/checks.sh` and runs tests that use YADE inside the `yade`
     launcher (see `env/README.md`)

## Since the last handoff (what git doesn't show)

- **Scope of #14, approved in conversation:** the script covers only what
  M1 needs. The TeX step of `paper build`, `pull`, `push`, `import`,
  `release`, `submit`, `--from-archive` and Apptainer come with their own
  units. Until then those commands get the default access (environment
  image, no network): they fail safely instead of being refused by name.
  There's no pull step: `docker run` and `podman run` pull a missing image
  by its digest themselves.
- **The lead chose** `HOME=/tmp` over creating `/tmp/home`, and to check
  `FORGE_REMOTE_*` values now rather than at M3. The lead asked Claude to
  merge #14, after CI passed.
- **Real Docker, checked with a throwaway probe** run as the `forge_yade`
  module through `./forge test` and `./forge plan`: everything in
  `host.md` §4 held. The probe's code and results are in #14's
  description; the probe isn't in the repo.
- **Podman 6.2.1 is installed on the Mac.** Creating its VM stalled for
  half an hour: an earlier `podman machine init` had been suspended with
  Ctrl-Z, not stopped, and kept the VM's lock, so later ones waited. At
  the lead's request Claude ended the two suspended ones, and the third
  then created the VM. On macOS, Podman 6's VM type is libkrun.
- **Surprises:**
  - Docker's `--tmpfs` is `noexec` by default, and `HOME=/tmp/home` didn't
    exist (decision 0007);
  - `--mount` is read as CSV: no comma or double quote in a mounted path;
  - the pinned environment image shares every layer with the pinned dev
    image, so pulling it took 2 seconds;
  - Docker Desktop shows every bind-mounted file as the Mac's user, so
    ownership can only be checked on Linux (`host.md` §7, item 5).
- **Approaches dropped:** the script setting
  `PYTHONPATH=/forge/repo/src:/opt/forge/site` (hard-codes an image
  folder); `-v` mounts (creates missing folders as root); creating `HOME`
  in the container's command. Worth doing at the next environment change:
  put `/forge/repo/src` on the image's `PYTHONPATH`, then drop the `sh -c`
  wrapper (decision 0007).
- **Copied to the knowledge base**, with the lead's approval (decision
  0004): `performance/debugging-docker-tmpfs-noexec.md`,
  `performance/debugging-docker-bind-mount-flags.md` and
  `recipes/pytest-posix-sh-script-tests.md`.
- **The first handoff of this session named branch commits** and the
  knowledge base's commits. Neither exists on `main` after the squash
  merge; this rewrite names only `main`, tags and pull requests (see
  "Waiting on the lead").
- **For the gate review (ARCH-7, by inspection):** the script is 183 lines,
  about half of them reading `forge.local.env` and checking the lock.
- **Leftovers on the Mac:** the spike image (above); local builds
  `forge-yade-environment:dev` and `forge-yade-dev:dev` (about 7 GB
  together); the pinned environment image, which shares its layers with
  the pinned dev image; Podman's VM (100 GB disk, allocated as used).
- Still true from before: run `git config core.hooksPath tools/hooks` on
  each new clone; only `-j1` runs repeat bit for bit; YADE logs carry a
  random cookie, so logs stay out of output checksums; use `iterPeriod`,
  not `realPeriod`; the knowledge base's master copy of `check_spec.py` is
  behind the repo's (the lead's call).
