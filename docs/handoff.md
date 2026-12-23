# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-23, by Claude, at the lead's request, with the amd64 runs
  still going
- **main:** dee471f (#56). This handoff's own pull request merges on top of
  it · **spec:** spec-v1 (ed0c732), amended since by decisions 0003 to 0006,
  0008, 0010, 0012 to 0015, 0021 and 0022. The host contract is amended by
  0007 and 0018 to 0021; the run-directory contract by 0008, 0009, 0011, 0012,
  0016 and 0022; the data store contract (0010) by 0013
- **Milestone:** M1, still open. Done since the last handoff: 312 replicates
  for the comparison (#55), and interrupted runs start over, since CPM can't
  resume from a checkpoint (#56, decision 0022)
- **Next: draft the studies specification** for cellular concrete. The lead
  chose on 2026-12-23 to start it before M1 closes (§12 has it written
  alongside M1 to M3). The graphical interface's and machine learning's specs
  still come after M1. It starts from:
  - what the project spec leaves to it: §8 (targets, tolerances, CAL-1 to
    CAL-3), §7.8's questions 2 and 3, §8.4, §12.4, §12.7 and §13.2;
  - the research report and its notes, listed under "Still true from before";
  - no lab data of our own (the lead, 2026-12-21);
  - what M1 measured: the scatter, below, and the packing's limit, under
    "Since the last handoff".
- **In flight: amd64's side of the comparison (criterion 4).** Started on
  2026-12-23 at 13:19 UTC: `gh run view 51342128431`. It takes 7 to 14 h. The
  Mac's 312 are complete, none failed. When amd64's are too, make the test,
  once: see "For the comparison". Until then, leave `analysis/` alone, so that
  both sides use the same code
- **The benchmark (ENV-8) ran on 2026-12-23,** and all of criterion 5's figures
  are in the spec (§4.3, §6.5, §7.8, §10.5): see "For the benchmark"
- **Still to do, to finish M1:**
  - rebuild the demo paper's exhibits from `main`, once the comparison is done,
    in a pull request of their own. They've been stale since #49, as agreed:
    `forge paper check demo` fails until then, so criterion 2 waits for it;
  - criterion 1 for real: a fresh clone, `forge run` and `forge paper build`;
  - the regression reference, with the R2 check moved onto its run. Decision
    0024 (branch `m1/regression-reference`) settles what it runs: M1's test at
    -1/s, 16 replicates, margins of 5% and 10%. Still to build: the study, its
    reference values from the Mac, and the test. Measure its time in CI first:
    an estimated 5 to 11 minutes, with about 9 free;
  - smaller items:
    - `forge check` doesn't notice a key metric that doesn't exist. `forge
      plan` only warns, and `forge compare` fails;
    - each push to a pull request runs CI twice, for `push` and for
      `pull_request`;
    - QUAL-11's uncited tests, the Podman check, Ctrl-C through `./forge run`
      in a real terminal (a SIGINT sent to its container stops it cleanly).
      QUAL-9's references are M2's (§12.2);
    - in run-directory.md §3, the broken claim's name and its `taken-over`
      file, as #33 built them;
  - then the gate review, and `spec-v2`.
- **Waiting on the lead:**
  - **a backup of `~/data/forge-yade`.** Pressing: it holds the only copy of
    the runs behind the committed exhibits, and of the comparison's Mac side.
    `~/code/drafts/` has none either;
  - whether to post the bug report on YADE's checkpoints, drafted in
    `~/code/drafts/yade-bug-cpmphys-not-saved.md`;
  - the size of §6.2's density sweep, when M2 is planned: 42 runs are too few
    for a 2% margin at 3% scatter;
  - the text and the author of `papers/demo/manuscript.tex`. Claude drafted
    the text, and "The forge-yade authors" is a placeholder;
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
  - 312 replicates on each side, both margins at 2%, one test. If it fails,
    that's the finding: no replicates are added until it passes. The study's
    config says how 300 became 312;
  - "the same study" is this second study, with M1's settings and seed;
  - the amd64 store is uploaded as an artifact of a public repo.
- **The Mac's 300:** peak stress 7.08 MPa, scatter 3.8%; modulus 1.888 GPa,
  scatter 8.5% (95% interval: 7.9% to 9.3%). Both look normal, with no
  outliers. If the two agree, and amd64 scatters alike, 312 pass 80% of the
  time.
- **A longer run goes with a lower modulus** (correlation -0.66 between the
  steps and the modulus): the seating stage seems to drive much of the
  modulus's scatter. Not looked into. It could make M2's sweeps cheaper.
- **The amd64 runs** were started with
  `gh workflow run amd64-comparison.yml --ref main`. They take 7 to 14 h, in up
  to six parts. Every part uploads its store as
  `store-part-<n>`, kept 90 days; part 6 has the whole of it, results
  included.
- **Making the test, once:** unpack that `store.tar` into a folder of its own
  outside the repo, then, on the Mac,
  `./forge compare m1-amd64-comparison --against
  <folder>/results/m1-amd64-comparison/<results-id>`.
  - `forge compare` takes `--against` as the original, so here differences are
    relative to amd64's means. Criterion 4 words it the other way round. At
    the margin that changes a difference by at most 0.04 points. The lead was
    asked before the amd64 runs started, and answered "proceed": the report
    says which way round it is;
  - it says so if the two sides used different analysis code. #52 changed
    none, so the Mac's runs at 927a5b0 are fine.
- **To say in the report:** a trial's ten amd64 replicates were seen before
  the number was fixed (#51's description has them), and the same seeds run
  again.
- **Runners differ.** Loading runs went at about 585 steps/s on an Intel Xeon
  6973P-C, 420 on an AMD EPYC 9V45, and 290 to 400 on an EPYC 9V74. The trial's
  runner made about 650. The Mac makes 1200 on power, and 750 on battery: so
  measure the benchmark (ENV-8) on power. One run made on both an Intel and an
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
- **It ran in 27 min,** from a clean clone at 6b95618: 8 min for the finest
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
    actionlint's (152 MB);
  - the store holds 348 runs and 318 packings, about 58 MB, besides the
    benchmark's: one packing complete, one failed, two interrupted. 18 of the
    runs are from the pilot's first attempt, before decision 0016;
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
