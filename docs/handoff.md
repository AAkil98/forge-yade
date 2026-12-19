# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-19, by Claude (session ended normally, after #18
  merged)
- **main:** 0fbe523 (#18, the run and packing directories' files and
  decision 0008). This handoff's own pull request merges on top of it ·
  **spec:** spec-v1 (ed0c732), amended since by decisions 0003 to 0006 and
  0008. Decision 0007 amends the host contract; 0008 also amends the
  run-directory contract
- **Milestone:** M1, building. Done since the last handoff: the package and
  `forge test`, which replaced `tools/ci/checks.sh` and runs in CI (#16);
  the config schemas (#17); the run and packing directories' files, their
  IDs and their reader (#18)
- **In flight:** this branch, `m1/session-close-2026-12-19`, and its pull
  request: this handoff, and two lessons written next to their code
- **Waiting on the lead:**
  - merging this branch's pull request;
  - still open from earlier sessions: whether `CLAUDE.md`'s closing step 2
    should say that the handoff names only `main`'s commits, tags and
    pull-request numbers; whether to remove the 3 GB spike image
    `forge-yade-spike:ubuntu26.04`; around 2027-01-17, one more dry-run
    report of the image pruning, then a one-line PR so the weekly run
    deletes. The question of adding `tools/ci` to the spec-checker command
    is gone with the folder (#16)
- **Next**, in the order I'd take them:
  1. `config/` and `forge check`: load the TOML configs, resolve catalog
     names and dotted-path overrides (ARCH-5), check every config in the
     repo (ARCH-11), and refuse unknown keys before anything runs (EXP-1)
  2. The packing unit, `sim/packing.py`: try `randomDensePack` in a periodic
     cell and `makeCloud` with compaction on a small specimen, choose on
     evidence (density, time, R2 with the same seed, fit to the box), then
     add the method's schema and `packing.npz`'s arrays to
     `run-directory/1` before any data exists (decision 0008)
  3. Smaller, any time before the gate: the generated config and command
     references (QUAL-9); QUAL-11's list of tests that cite no requirement;
     import-linter rules (ARCH-1, ARCH-9); the Podman check (`host.md` §7,
     item 4, with `--integration`); the third schema unit, results,
     exhibit provenance and `paper.toml`, before `analysis/` and
     `exhibits/`

## Since the last handoff (what git doesn't show)

- **Approved in conversation:**
  - #16 as proposed: `forge test` runs every check, then names those that
    failed; `--quick` and the full tier run the same checks until
    simulation tests exist; `--integration` is a usage error until the
    Podman unit. The runner for tests inside the `yade` launcher waits for
    the first simulation test.
  - Schemas in three units. The lead merged the second's two halves (inputs
    and IDs; provenance and the other records) into one unit, #18.
  - The packing method isn't chosen: the packing unit picks it on evidence,
    and the recipe gets its `method` field then.
  - CPM's schema requires the 7 values YADE's own example sets, plus the
    interaction radius. Its other 16 settings keep YADE's defaults until a
    study needs one, then come in as optional fields. (Claude said 15 in
    conversation; the count below is the checked one.)
  - No schema invents a default: only one thread (REPRO-5) and the 2%
    margin (REPRO-6). Numerical settings sit in `[base.numerics]`;
    computing needs are in seconds and bytes.
  - Decision 0008's three recommendations, as written in it.
  - The lead asked Claude to merge #16, #17 and #18, each after CI passed.
- **Checked in the pinned images on 2026-12-19:**
  - pydantic 2.13.5's strict mode turns `1` into `1.0` in a float field,
    and refuses `true` for an int, `"1"` for a float and `1.0` for an int;
  - YADE 2026.1.0's `randomDensePack` takes `seed`, and its cache
    (`memoizeDb`) is off by default; `makeCloud` takes `seed` too, and
    both read `rRelFuzz` as radii uniform over `r * (1 ± rRelFuzz)`;
  - `CpmMat` has 15 settings, `Law2_ScGeom_CpmPhys_Cpm` 6 and
    `Ip2_CpmMat_CpmMat_CpmPhys` 2 (`E`, `cohesiveThresholdIter`), not
    counting `id` and `label`. The schema sets 7 of `CpmMat`'s.
- **Measured, for M1's pass criterion 5 (CI minutes per push):** each
  `checks` job takes 35 to 55 seconds, pulling the 3.5 GB dev image
  included. A push with an open pull request runs four jobs: two
  architectures, for the push and for the pull request.
- **Surprises:**
  - A made-up token split as `"ghp" + "_" + "…"` still reached gitleaks:
    Python folds it into one constant in the bytecode cache. Written in
    `tests/unit/test_cli.py`.
  - Strict mode accepts timestamps as strings only when validating JSON.
    Tests that validated Python dicts passed on that error instead of the
    one they meant. Written in `schemas/base.py` and the tests' `validate`.
  - Ruff's TC001 asked to move pydantic models' imports under
    `TYPE_CHECKING`, which would break them; and ERA001 reads
    `# Word: text.` as code. Both written in `pyproject.toml`.
  - `git add` of a path already staged for deletion fails the whole
    command, so nothing was committed the first time for #16; the branch
    was pushed at `main`'s commit, which did no harm.
- **Approaches dropped:** `"_".join([...])` for the fake token (Ruff's
  FLY002 wants it back as one literal); Python-mode validation in the
  tests of files; splitting #18 in two.
- **For the gate review (ARCH-7, by inspection):** the script is unchanged
  since #14. CI now runs it on every push.
- **Leftovers on the Mac:** the spike image; local builds
  `forge-yade-environment:dev` and `forge-yade-dev:dev` (about 7 GB
  together); the pinned images; Podman's VM (never started).
- Still true from before: run `git config core.hooksPath tools/hooks` on
  each new clone; only `-j1` runs repeat bit for bit; YADE logs carry a
  random cookie, so logs stay out of output checksums; use `iterPeriod`,
  not `realPeriod`; the knowledge base's master copy of `check_spec.py` is
  behind the repo's (the lead's call).

## Lessons copied to the knowledge base (decision 0004)

The lead agreed at the close. Each applies beyond this project, and is in
the knowledge base's `performance/` folder:

1. `debugging-secret-scanner-bytecode-folding.md`: a fake secret split into
   string literals still reaches a secret scanner that reads `__pycache__`,
   since CPython folds `"a" + "b"`. Use an f-string with a name.
2. `debugging-pydantic-strict-mode-inputs.md`: in strict mode, JSON input
   takes ISO timestamps and Python input doesn't; an int is accepted into
   a float field. In negative tests, assert that exactly one error
   occurred.
3. `debugging-ruff-pydantic-false-positives.md`: list the model base
   classes in `runtime-evaluated-base-classes`, or TC001 breaks the
   models; ERA001 flags `# Word: text.` comments.
4. `debugging-git-add-staged-deletion.md`: `git add a b`, where `b` is
   staged for deletion, fails with `fatal: pathspec` and stages nothing.
