# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Updated:** 2026-12-24, by Claude, during a session, with CI's YADE
  tests run in parallel
- **main:** af0012b (#73). This handoff's own pull request merges on top of
  it · **spec:** spec-v1 (ed0c732), amended since by decisions 0003 to 0006,
  0008, 0010, 0012 to 0015 and 0021 to 0024. The host contract is amended by
  0007, 0018 to 0021 and 0025; the run-directory contract by 0008, 0009, 0011,
  0012, 0016, 0022, 0026 and 0027; the data store contract (0010) by 0013
- **Milestone:** M1 is built and all five of its criteria are met. Only the spec
  update keeps it open, and the lead put that on hold on 2026-12-24: don't touch
  the spec until they say so. Done since #57:
  - **criterion 1 passes, on `main` at af9bce6,** on 2026-12-24. The README's two
    blocks of commands, run word for word with an empty home folder, went from
    `git clone` to the paper's PDF in 10 min, with nothing else done by hand.
    All 10 packings and 10 runs came out identical to the originals, and so did
    the figure and the value. A first trial, at 48242ef, gave the same. The
    images were already on the Mac, so their first download wasn't tested;
  - **the integration tier passes** at the same commit, on the Mac and on Linux
    (its workflow, started by hand), as QUAL-5 asks for a gate;
  - **criterion 4 passes:** the Mac and amd64 agree on both key metrics. See
    "The comparison with amd64";
  - goal G6, usable without knowing DEM (#58, decision 0023);
  - the benchmark, and with it all of criterion 5's figures in the spec (#59):
    see "For the benchmark";
  - the regression reference, `m1-regression` (#60, #61, decision 0024). The R2
    check stays on the launching tests' study;
  - the demo paper's exhibits, rebuilt from `main` at 53f7e94 (#62), then at
    e1f6cc6 (#69). `forge paper check demo` passes (criterion 2). Neither time
    did the value or the figure change by a byte;
  - a key metric that doesn't exist is refused when a study is loaded, so by
    `forge check`, `plan` and `run` too (#64). `plan` used to warn only, and
    `compare` failed once every run was done;
  - CI checks each commit once (#65): a pull request from a branch of this repo
    no longer starts its own run. Limiting pushes to `main` instead would have
    gone against QUAL-8's "every push";
  - the integration tier, `forge test --integration`, with Docker only (#66,
    decision 0025). QUAL-5 asks for it at each milestone gate: run it on the
    Mac, and its workflow on Linux, before the gate review. Podman waits for a
    machine that needs it (the lead asked why we'd need it, on 2026-12-24);
  - Ctrl-C at a real `forge run`, in a pseudo-terminal: it stops at once, with
    exit code 130 and its claims released;
  - every requirement verified by test whose code exists is now cited by one
    (QUAL-11, ROAD-1; #67). `tests/repo/` checks the repo itself: pins, decision
    records, spec changes, silenced findings, this handoff's commits, and what
    git holds. The 26 left uncited wait for code that comes after M1;
  - the demo paper's author is Abderrahim Akil, and the modulus fit needs three
    rows in its band (both the lead's, 2026-12-24; #68). No stored run loses its
    modulus: of 680, 675 have 10 rows or more, with the same metrics as before,
    and the other 5 were refused already. Those are the pilot's runs that ended
    while seating (decision 0016);
  - the run-directory contract says how an abandoned claim is taken over (#69,
    decision 0026). Writing that down showed that two launchers could end up
    holding one run; fixed since (#70, decision 0027);
  - the lead approved the text of `papers/demo/manuscript.tex` on 2026-12-24.
- **The gate review of M1:** an independent, read-only agent read `main` at
  5e579c5 on 2026-12-24. Its verdict: all five criteria hold, and M1 can close
  once QUAL-5's commit hook exists. It recomputed criterion 4 from the stored
  runs, with the same result. Since then:
  - the `pre-commit` hook exists, and so do the checks that Appendix A promised
    and no test made (#71): REPRO-4's clock and cache, DATA-2's paths, and
    QUAL-2's list of parts. 28 requirements are uncited, all for later
    milestones. #67 had checked that requirements were cited, not that the tests
    covered all of Appendix A;
  - the final runs pass, as above.
- **What's left of M1: the spec update,** on hold. ROAD-1 needs it to close a
  milestone, and `spec-v2` tags it. By decision record, for the lead to review:
  - ENV-4 in Appendix A: planning doesn't "refuse" mixed environments, since a
    plan has only one, and runs from another don't count;
  - ENV-7: nothing records a study's actual computing needs. Claude proposed
    moving that half to M2. Run times are stored, peak memory isn't;
  - EXP-10: the runner also uses pydantic, not only the standard library.
    Appendix A's check of its imports doesn't exist yet;
  - CONCEPT-1: the glossary lacks claim, launcher, attempt, fingerprint, key
    metric, margin, platen and seating;
  - §10.5's CI times: up to 15.0 min on amd64, not 13, and nothing enforces
    QUAL-5's 15. QUAL-8's "every pull request" is out of date since #65;
  - criterion 4's result isn't in the spec, and RISK-4 still awaits it;
  - §12.2 lists what M1 built already; EXP-4 is in no milestone;
  - risks: the reader would raise 1, 2 (explicit pores), 3, 6 and 8, lower 7
    for runs, and add two: CPM's runs can't resume, and M1's packing recipe
    fails with finer spheres. Claude proposed starting M2 with CPM's fit to a
    published curve, since a failure there changes what follows;
  - minor: the regression reference was made at a commit that isn't on `main`
    (note it in 0024); 0009 cites CAL-6 for CAL-7; §5.3's layout; and
    `catalog/packings/cube-50mm.toml` points to this file, which is rewritten.
- **The studies specification is parked,** at the lead's request: see "For the
  studies spec". The graphical interface's and machine learning's specs still
  come after M1.
- **The quick tier takes 28 s on the Mac,** down from 58, since its tests run in
  six processes at once (`cli.plain_tests`). About half of the tests' time goes
  to reading the repo through Docker's file sharing: on a copy inside the
  container they took 9.6 s instead of 20. Not done, since it would test a copy.
- **Where CI's time goes,** measured on nine commits on 2026-12-25. The regression
  test takes over half of a job: about 5.3 min on arm64 (5.1 to 5.7), and 7.2 on
  amd64 (4.5 to 9.3). It uses all four CPUs, and its spread on amd64 explains
  nearly all of a job's, up to 14.9 min of the full tier's 15.
  - The plain tests went from about 50 to 20 s (#73). The simulation tests took
    2.1 to 2.4 min one after the other. In this handoff's own pull request, their
    files run at once: 38 s instead of 123 on four of the Mac's CPUs.
  - A second regression study of the same size, for M2's second material (§12.2),
    won't fit in 15 min on a slow runner. Claude proposed a CI job for each
    regression study. It changes the checks that `main` requires and §10.5, so it
    goes with the spec update.
- **No backup of the data stores for now:** the lead set it aside on 2026-12-24.
  `~/data/forge-yade` holds the only copy of the runs behind the committed
  exhibits, so look twice before deleting anything there.
- **Waiting on the lead:**
  - when to update the spec. Two choices in it are theirs: whether ENV-7's second
    half moves to M2, and whether M2 starts with CPM's fit;
  - whether to post the bug report on YADE's checkpoints, drafted in
    `~/code/drafts/yade-bug-cpmphys-not-saved.md`;
  - the size of §6.2's density sweep, when M2 is planned: 42 runs are too few
    for a 2% margin at 3% scatter;
  - still open from earlier sessions:
    - how a study's override of a material value is credited;
    - whether to exempt `forge check` from needing a data store;
    - around 2027-01-17, one more dry-run report of the image pruning, then a
      one-line PR so the weekly run deletes.

## The comparison with amd64 (criterion 4: passed on 2026-12-24)

- **The result,** from `forge compare`, run once on the Mac with the code merged
  as 53f7e94:

  | Metric | Difference | 90% interval | Margin |
  |---|---|---|---|
  | Peak stress | +0.1% | -0.4% to +0.6% | 2% |
  | Elastic modulus | +0.5% | -0.7% to +1.6% | 2% |
  | Strain at peak | -0.4% | -1.5% to +0.6% | not tested |

- **Checked before the test:** 312 runs complete on each side, the same inputs
  and seeds in all 312 pairs, every output matching its checksum, and no
  uncommitted code.
- **To say wherever it's reported:**
  - differences are relative to amd64's means, since `forge compare` takes
    `--against` as the original. Criterion 4 words it the other way round. At
    the margin that changes a difference by at most 0.04 points. The lead was
    asked before the amd64 runs started, and answered "proceed";
  - a trial's ten amd64 replicates were seen before the number was fixed (#51's
    description has them), and the same seeds ran again;
  - 180 of the amd64 runs were made on an Intel Xeon 6975P-C, and 132 on an AMD
    EPYC 9V74. Four were interrupted when a part ended, and started over
    (decision 0022);
  - it says that the result doesn't depend on the architecture. It doesn't say
    that the material is right.
- **Agreed with the lead, before any of this study's amd64 runs:** 312
  replicates on each side, both margins at 2%, one test, and no replicates
  added afterwards. "The same study" is this second study, with M1's settings
  and seed.
- **Where amd64's store is:** `~/data/forge-yade-amd64-comparison` on the Mac
  (59 MB), and until 2027-03-23 as `store-part-6` of
  `gh run view 51342128431`. The runs took 9 h 20 min.
- **The Mac's scatter,** over its first 300: 3.8% for the peak stress (mean
  7.08 MPa), and 8.5% for the modulus (mean 1.888 GPa; 95% interval of the
  scatter: 7.9% to 9.3%). Both look normal, with no outliers.
- **A longer run goes with a lower modulus** (correlation -0.66 between the
  steps and the modulus): the seating stage seems to drive much of the
  modulus's scatter. Not looked into. It could make M2's sweeps cheaper.
- **Runners differ.** Loading runs went at about 585 steps/s on an Intel Xeon
  6973P-C, 420 on an AMD EPYC 9V45, and 290 to 400 on an EPYC 9V74. The Mac
  makes 1200 on power, and 750 on battery. One run made on both an Intel and an
  AMD runner came out identical to the byte. That's one run: no proof that all
  do.

## For the benchmark

- **What happened (2026-12-23):** the study fills M1's 50 mm cube with spheres
  of 2.5, 1.5, 1.0 and 0.7 mm mean radius. The 1.5 mm packing reached its
  200,000 steps with an unbalanced force of 0.11, against a limit of 0.001.
  Claude stopped the two finer ones after 14 minutes, unfinished. None of the
  four runs was made.
- **Why:** at a solid fraction of 0.60, the 1.5 mm packing comes apart. In a
  throwaway test its largest overlap fell to 0.00%, where M1's stays at 2.4%.
  At 0.62 it holds (2.2% to 2.4%, two seeds), but settles slowly: still 0.005
  to 0.009 after about 42,000 steps. Probably the walls help small packings
  jam, and less so as the spheres get smaller. That part isn't tested.
- **Settled with the lead (2026-12-23),** for the finer sizes in this study
  only: an unbalanced force limit of 0.05, and a solid fraction of 0.62 at 1.5
  and 1.0 mm. At 0.7 mm it's the lower of 0.63 and 0.64 that settles: 0.63. Good
  enough for measuring speed, not for results.
- **The finer the spheres, the denser the packing must be.** At 0.62, packings
  reached 0.05 after about 13,500 steps at 2.0 mm, 14,600 at 1.5, 15,200 at 1.2
  and 16,800 at 1.04. At 0.7 mm one was still going after 54,000. At 0.63 it
  took 15,600 steps, and at 0.64 14,200.
- **One process at a time:** with three at once, the largest packing went nearly
  30% slower on the Mac. Studies that run many at once are slower per run than
  the benchmark says.
- **It ran in 27 min,** from a clean clone of #59's branch: 8 min for the finest
  packing and 14 for its run. A single run each, so the speeds have no scatter.
- **Fine specimens are expensive:** at M1's loading rate, about 3 h a run with
  17,000 spheres and 14 h with 50,000. That bears on the studies spec, whose
  carved voids need finer spheres than M1's.
- **It matters for M2 and the studies spec:** larger or finer specimens can't
  use M1's recipe as it is, and calibrated values hold only for the packing
  density they were calibrated at (CAL-6). Settle the density first. M1's own
  318 packings all settled.
- **Run it on power,** with macOS's low power mode off (`pmset -g`, `powermode
  0`), and nothing else running. This Mac turns it on when on battery, which is
  the likely reason runs drop from 1200 to 750 steps/s.

## For the studies spec (parked on 2026-12-23, at the lead's request)

- **Where it is:** the branch `m1/studies-spec`, at d262169, without a pull
  request. Sections 1 and 2 of 7 are drafted. The lead approved section 2's
  targets, and bending as the test that sets the strength in tension. Next is
  section 3, the model.
- **It starts from:**
  - what the project spec leaves to it: §8 (targets, tolerances, CAL-1 to
    CAL-3), §7.8's questions 2 and 3, §8.4, §12.4, §12.7 and §13.2;
  - goal G6: calibration may need only tests that an ordinary materials lab
    can do (decision 0023);
  - the research report and its notes, listed under "Still true from before";
  - no lab data of our own (the lead, 2026-12-21);
  - what M1 measured: the scatter, and the packing's limit, both above.
- **The problem to settle first:** the paper asks whether one solid, with
  spherical voids carved out, predicts AAC's strength at other densities. AAC's
  strength follows its density to a power of 1.5 to 2.6. The model's follows it
  to about 4 or more, so as it stands the answer would be no.
- **What was tried (2026-12-23):** throwaway runs with M1's uncalibrated
  material, on two packings unless said otherwise, at about 20% of voids. They
  were loaded at -1/s, ten times M1's rate. For the solid that changes the peak
  stress by 1.6% (the pilot); with voids it's untested. The spec's §1 doesn't
  say so yet. Scripts and raw results:
  `~/code/drafts/forge-yade-void-trials-2026-12-23/`.
  - **no single setting fixes it.** Unchanged, the power is 4.3. With another
    friction angle, ductility, cohesion, shear stiffness or platen friction it's
    4.2 to 5.3; with CPM's crushing limit (`epsSoft`) 4.4 to 4.9; with
    overlapping or mixed voids 4.5 to 4.8; with evenly spaced voids 5.0 to 5.5;
  - **longer bonds only seem to help** (3.4 to 3.5): some reach straight across
    a void. With those cut it's 4.5 to 6.3. Any carving method must cut them;
  - **the elastic part is sound:** with breaking switched off, stiffness
    follows a power of 2.4. The excess comes from how the model breaks;
  - **coarse spheres make it worse, but aren't the main cause.** The same two
    layouts of 12.5 mm voids, in packings grown at a solid fraction of 0.62:

    | Sphere width | Spheres across a void | Packings | Strength | Stiffness |
    |---|---|---|---|---|
    | 6.25 mm | 2.0 | 4 | 6.1 | 7.6 |
    | 5.0 mm | 2.5 | 4 | 6.0 | 4.8 |
    | 3.0 mm | 4.2 | 3 | 4.6 | 3.4 |
    | 2.1 mm | 6.0 | 2 | 4.4 | 2.5 |

    So the studies need a minimum of spheres across a void. The spec's §1 says
    the same from a weaker comparison, across two packing recipes: replace its
    numbers with these.
- **Not tried:** a calibrated material, bending, M1's own loading rate, other
  void shares at the finest size, or a solid that changes with density.

## Since the last handoff (what git doesn't show)

- **Approved in conversation (2026-12-23):** starting the amd64 runs, decision
  0022, the bug report's draft (not posting it), and the benchmark as first
  designed.
- **Three replicates understate the scatter.** The pilot gave 2.0% and 4.2%;
  300 gave 3.8% and 8.5%, for the peak stress and the modulus.
- **Errata left as they are:** #44's description says that the Mac's TeX image
  isn't the pinned one. It is: `4817e449…` is the multi-architecture index
  that contains the pinned arm64 image. Decision 0011's 0.3 MPa "tensile
  strength" is `sigmaT`, the cohesion in shear.
- **Honest gaps:**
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
    actionlint's (152 MB);
  - the store holds 368 runs and 341 packings, 72 MB, the benchmark's and the
    regression reference's included. 18 of the runs are from the pilot's first
    attempt, before decision 0016;
  - the scratchpad holds the clone that made the Mac's runs, and the
    checkpoint and packing probes. They're gone at the next reboot, and nothing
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

Proposed, not copied yet. The nineteen before them are all copied.

1. YADE's `O.save` leaves out part of CPM's contact state, so a resumed run is
   wrong without any warning. Before relying on a simulator's checkpoints,
   compare a resumed run with an uninterrupted one (decision 0022).
2. macOS's low power mode, on when on battery, goes with simulations a third
   slower. Check `pmset -g` before timing anything.
3. Before a long run over a range of sizes, try the extremes for a minute. A
   sphere packing recipe that settles with 1,000 spheres can fail with 5,000
   (`catalog/packings/cube-50mm.toml`).
