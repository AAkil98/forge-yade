# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-22, by Claude, at the lead's request: the second session
  of that day, with the Mac's runs still going
- **main:** 6a0cb95 (#52). This handoff's own pull request merges on top of
  it · **spec:** spec-v1 (ed0c732), amended since by decisions 0003 to 0006,
  0008, 0010, 0012 to 0015 and 0021. The host contract is amended by 0007 and
  0018 to 0021; the run-directory contract by 0008, 0009, 0011, 0012 and 0016;
  the data store contract (0010) by 0013. No decision record this session
- **Milestone:** M1, building. Done since the last handoff: the comparison's
  study, `m1-amd64-comparison`, and the workflow that runs it on amd64 (#51),
  then more parts for slow runners (#52)
- **In flight: the comparison with amd64 (criterion 4).** The Mac's side
  started on 2026-12-22 at 21:29 UTC, from a clean clone at 927a5b0. By 21:57
  all 290 packings and 6 of the 290 runs were made, none failed. At that pace
  it ends about 01:15 UTC on 2026-12-23. It runs inside the session that
  started it, so closing that session early stops it: nothing complete is lost
- **Next: finish the Mac's side, then settle the number.**
  1. `./forge plan m1-amd64-comparison`. If any run is still `new`, run
     `caffeinate -is ./forge run m1-amd64-comparison --jobs 6` from a clean
     clone of `main` with the Mac's `forge.local.env`: it makes only what's
     missing;
  2. once all 300 are `done`, `forge plan` decides. No warning: 300 stands. A
     warning: a pull request raises `replicates` to the number it gives, once,
     and the Mac makes the extra runs;
  3. `./forge results m1-amd64-comparison` gives the scatter to report;
  4. on the lead's go-ahead, start the amd64 runs. See "For the comparison".
- **After that,** to finish M1:
  - rebuild the demo paper's exhibits from `main`, in a pull request of their
    own. They've been stale since #49, as agreed: `forge paper check demo`
    fails until then, so criterion 2 waits for it;
  - criterion 1 for real: a fresh clone, `forge run` and `forge paper build`;
  - the regression reference, with the R2 check moved onto its run. **It
    can't be M1's study as it stands:** see the lead's list below;
  - criterion 5's measurements, written into the spec. Known so far: 0.11 to
    0.16 MB a run; arm64 runners are available; a CI job takes 4 to 5.7
    minutes, and a push to a pull request starts four. Still to do: resuming
    from a checkpoint, and the benchmark;
  - smaller items:
    - `forge check` doesn't notice a key metric that doesn't exist. `forge
      plan` only warns, and `forge compare` fails;
    - each push to a pull request runs CI twice, for `push` and for
      `pull_request`;
    - QUAL-11's uncited tests, the Podman check, Ctrl-C through `./forge run`
      in a real terminal. QUAL-9's references, listed here before, are M2's
      (§12.2);
    - in run-directory.md §3, the broken claim's name and its `taken-over`
      file, as #33 built them.
- **Then:** the long brainstorming session for the three specs (the studies,
  a graphical interface, machine learning), which the lead put after M1.
- **Waiting on the lead:**
  - **a backup of `~/data/forge-yade`.** Pressing: it holds the only copy of
    the runs behind the committed exhibits, and now of the comparison's Mac
    side. `~/code/drafts/` has none either;
  - **what the regression reference runs** (QUAL-3). §12.1 names M1's study,
    but its modulus needs about 190 replicates for a 2% margin, at about 330 s
    each on a runner. The full tier has about 9 of its 15 minutes left, room
    for about 7. A smaller, faster study with wider margins needs a decision
    record;
  - the size of §6.2's density sweep, when M2 is planned: 42 runs are too few
    for a 2% margin at 3% scatter;
  - the text and the author of `papers/demo/manuscript.tex`. Claude drafted
    the text, and "The forge-yade authors" is a placeholder;
  - whether to copy this session's lessons, below;
  - still open from earlier sessions:
    - whether the modulus fit needs more than two rows in its band;
    - how a study's override of a material value is credited;
    - whether to exempt `forge check` from needing a data store;
    - whether `CLAUDE.md`'s closing step 2 should say that the handoff names
      only `main`'s commits, tags and pull-request numbers;
    - around 2027-01-17, one more dry-run report of the image pruning, then a
      one-line PR so the weekly run deletes.

## For the comparison

- **Agreed with the lead, before any of this study's amd64 runs:**
  - 300 replicates on each side, both margins at 2%, one test. If it fails,
    that's the finding: no replicates are added until it passes;
  - the Mac's 300 run first. If `forge plan` still warns, the number is
    raised once, to the one it gives. The study's config holds this rule;
  - "the same study" is this second study, with M1's settings and seed;
  - the amd64 store is uploaded as an artifact of a public repo.
- **300 are enough up to a scatter of about 8.4%.** Over the first ten, the
  Mac's was 4.7% for the peak stress and 6.7% for the modulus.
- **Running amd64:** `gh workflow run amd64-comparison.yml --ref main`. It
  takes 7 to 14 h, in up to six parts. Every part uploads its store as
  `store-part-<n>`, kept 90 days; part 6 has the whole of it, results
  included.
- **Making the test, once:** unpack that `store.tar` into a folder of its own
  outside the repo, then, on the Mac,
  `./forge compare m1-amd64-comparison --against
  <folder>/results/m1-amd64-comparison/<results-id>`.
  - `forge compare` takes `--against` as the original, so here differences are
    relative to amd64's means. Criterion 4 words it the other way round. At
    the margin that changes a difference by at most 0.04 points. Settle it
    with the lead before the test, not after;
  - it says so if the two sides used different analysis code. #52 changed
    none, so the Mac's runs at 927a5b0 are fine.
- **To say in the report:** a trial's ten amd64 replicates were seen before
  the number was fixed (#51's description has them), and the same seeds run
  again.
- **Runners differ.** Loading runs went at about 585 steps/s on an Intel Xeon
  6973P-C, 420 on an AMD EPYC 9V45, and 290 to 400 on an EPYC 9V74. The trial's
  runner made about 650, and the Mac makes 755 to 1200. One run made on both an
  Intel and an AMD runner came out identical to the byte. That's one run: no
  proof that all do.

## Since the last handoff (what git doesn't show)

- **Approved in conversation (2026-12-22):** the unit, the sizing rule above
  and the public artifact. The lead had been given 86% as the chance that 300
  pass, but not that it's 36% at the scatter's upper end; they were told this
  session.
- **#51 merged at its first green commit,** while the change to six parts was
  being tested, so #52 carries it.
- **Three replicates understate the scatter.** The pilot gave 2.0% and 4.2%;
  ten gave 4.7% and 6.7%.
- **One of M1's first ten replicates has a much longer seating stage** than
  the others, and probably the lowest modulus (1.70 GPa). Not looked into.
  With 300, it can be seen whether that's rare.
- **Errata left as they are:** #44's description says that the Mac's TeX image
  isn't the pinned one. It is: `4817e449…` is the multi-architecture index
  that contains the pinned arm64 image. Decision 0011's 0.3 MPa "tensile
  strength" is `sigmaT`, the cohesion in shear.
- **Honest gaps:**
  - the comparison has never passed on real data;
  - the curve after the peak still depends on rate and damping, and the
    material is 1.8 times too strong (decision 0017). Both are M2's;
  - CPM's contacts never damage in compression in the pinned YADE. `epsSoft`,
    off by default, is the first remedy, by decision record;
  - `main`'s ruleset hasn't been tested by a direct push.
- **Traps:**
  - **run long studies from a clean clone,** not from the checkout being
    edited: a run records uncommitted changes. Its `forge.local.env` points to
    the real store;
  - any edit to `analysis/`, `exhibits/` or `schemas/results.py`, even to a
    comment, makes the exhibits stale. An edit to a schema that `sim/` imports
    can make runs stale: check with `forge plan` before committing;
  - results computed from uncommitted code keep the same ID, and would block
    a paper. `forge paper build` refuses to start, and names the way out;
  - after switching branches, a folder holding only `__pycache__` can fail
    `tests/unit/test_imports.py` (its `existing()` says why);
  - check that a pull request is still open before pushing to it: a push after
    the merge brings its deleted branch back;
  - a workflow file GitHub can't read shows only as a failed run of 0 s. Lint
    it first: `docker run --rm --network none -v "$PWD":/repo:ro -w /repo
    rhysd/actionlint .github/workflows/<file>`.
- **Leftovers:**
  - on the Mac: the arm64 images, the TeX image under two digests, and
    actionlint's (152 MB), pulled this session;
  - once the Mac's side is complete, the store holds 336 runs and 306
    packings, about 60 MB. 18 of the runs are from the pilot's first attempt,
    before decision 0016;
  - the scratchpad's clone that makes the Mac's runs, and the rehearsals'
    stores, are gone at the next reboot. Once the runs are made, nothing
    depends on them;
  - the M1 status report is `~/code/drafts/forge-yade-state-of-M1-latest.md`,
    refreshed this session.
- **Still true from before:**
  - run `git config core.hooksPath tools/hooks` on each new clone;
  - only `-j1` runs repeat bit for bit;
  - YADE logs carry a random cookie, so logs stay out of output checksums;
  - use `iterPeriod`, not `realPeriod`;
  - a NaN in CPM's contact law aborts YADE; the launcher records it as
    `non-finite`;
  - a results write interrupted mid-way leaves a hidden folder in
    `results/<study>/` until cleaned (DATA-4);
  - no lab data: targets come from public sources (the lead, 2026-12-21).
    The spec's §7.8 and RISK-3 are updated at M1's end (ROAD-1);
  - probes of YADE:
    - run `docker run --rm --network none` on the environment image by
      digest, with the repo mounted read-only at `/forge/repo` and the
      scripts at `/probe`, as
      `sh -c 'cd /tmp && yade -j1 -n -x /probe/<script>.py'`;
    - to import pytest or the test helpers inside YADE, add the tools
      venv's `site-packages` to the end of `PYTHONPATH`;
    - plain `python3 -I` in the images finds the packages only with
      `/opt/forge/site` and `/forge/repo/src` on `sys.path`;
    - Ruff on a read-only mount needs `RUFF_CACHE_DIR` set to a writable
      folder;
  - for the gate review (ARCH-3, by inspection): `sim/` holds the platens'
    span and half-thickness as geometry constants, justified in decision
    0011 as not changing results;
  - the knowledge base's master copy of `check_spec.py` is behind the
    repo's (the lead's call);
  - the research report `~/code/drafts/reports/CPM values for cellular
    concrete.md` and its notes in `~/code/drafts/research_notes/` feed the
    studies spec.

## Lessons for the knowledge base (decision 0004)

Proposed to the lead, not yet copied. All fifteen earlier ones were copied by
the end of 2026-12-22; they're in this file's history.

1. Sizing an equivalence test: give the chance of passing over the scatter's
   whole confidence interval, not only at its estimate. Here it was 86% at the
   estimate, and 36% at the upper end. Measuring one side's scatter first, and
   fixing the number from it before the other side runs, keeps the test honest
   (`studies/m1-amd64-comparison/study.toml`).
2. GitHub's hosted runners: two jobs of one workflow can get different CPUs,
   and simulations ran at half the speed on one. Size chained jobs for the
   slowest, and record the CPU (`.github/workflows/amd64-comparison.yml`).
3. GitHub Actions: expressions have no arithmetic. Do sums in the shell, and
   run actionlint before pushing.
4. Work longer than a job's 6 h: stop it with `timeout`, whose status 124
   tells a time limit from a failure, and hand its state on as a tar file in
   an artifact, since artifacts lose permissions and empty folders.
