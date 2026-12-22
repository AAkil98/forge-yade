# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-22, by Claude, at the lead's suggestion after #49
  merged
- **main:** 9c30431 (#49, `forge compare`). This handoff's own pull request
  merges on top of it · **spec:** spec-v1 (ed0c732), amended since by
  decisions 0003 to 0006, 0008, 0010, 0012 to 0015 and 0021. The host
  contract is amended by 0007 and 0018 to 0021; the run-directory contract by
  0008, 0009, 0011, 0012 and 0016; the data store contract (0010) by 0013
- **Milestone:** M1, building. Done since the last handoff:
  - the pilot, twice: it exposed a stopping rule that fired before the
    specimen was seated (#42, decision 0016). The rerun settled the rate and
    kept the material (#43, decision 0017);
  - exhibits (#44), `forge paper build`, M1's study and the demo paper's
    sources (#45, decision 0018), and the full tier compiling papers (#46,
    decision 0019);
  - `forge paper check` (#47, decision 0020);
  - the demo paper's exhibits, built from `main` (#48). With them,
    `results/1` and `exhibits/1` are no longer drafts;
  - `forge compare`, `forge plan`'s warning about too few replicates, and
    REPRO-6 corrected to count replicates (#49, decision 0021).
- **In flight:** nothing but this handoff
- **Next: the comparison with amd64 (criterion 4).** The lead agreed to all
  three points on 2026-12-22; nothing is written yet:
  1. **300 replicates on each architecture, and both 2% margins stay.**
  2. **A study of its own,** with M1's settings and seed 20261222, so the ten
     existing arm64 runs count. The demo study stays at ten replicates, so
     that rebuilding the paper from a fresh clone stays quick. This is how the
     lead reads criterion 4's "the same study": the unit's pull request has
     to say so.
  3. **The number is fixed, and the test runs once.** If it fails, that is
     reported and decided openly; no replicates are added until it passes.

  To build: the study config, and a workflow started by hand that runs it on
  an amd64 runner and uploads the store. After both merge, run each side from
  a commit on `main`. See "For the comparison" below.
- **After that,** to finish M1:
  - rebuild the demo paper's exhibits from `main`, in a pull request of their
    own. They've been stale since #49, as agreed: `forge paper check demo`
    fails until then, so criterion 2 waits for it;
  - criterion 1 for real: a fresh clone, `forge run` and `forge paper build`;
  - the regression reference, with the R2 check moved onto its run;
  - criterion 5's measurements, written into the spec. Known so far: about
    0.1 MB a run; arm64 runners are available; a CI job takes 4 to 5.5
    minutes. Still to do: resuming from a checkpoint, and the benchmark;
  - smaller items:
    - `forge check` doesn't notice a key metric that doesn't exist. `forge
      plan` only warns, and `forge compare` fails;
    - each push to a pull request runs CI twice, for `push` and for
      `pull_request`;
    - QUAL-9's references, QUAL-11's uncited tests, the Podman check, Ctrl-C
      through `./forge run` in a real terminal;
    - in run-directory.md §3, the broken claim's name and its `taken-over`
      file, as #33 built them.
- **Then:** the long brainstorming session for the three specs (the studies,
  a graphical interface, machine learning), which the lead put after M1.
- **Waiting on the lead:**
  - **a backup of `~/data/forge-yade`.** It's now pressing: it holds the only
    copy of the runs behind the committed exhibits (7.3 MB). `~/code/drafts/`
    has none either;
  - the size of §6.2's density sweep, when M2 is planned: 42 runs are too few
    for a 2% margin at 3% scatter;
  - the text and the author of `papers/demo/manuscript.tex`. Claude drafted
    the text, and "The forge-yade authors" is a placeholder;
  - the lessons for the knowledge base, below;
  - still open from earlier sessions:
    - whether the modulus fit needs more than two rows in its band;
    - how a study's override of a material value is credited;
    - whether to exempt `forge check` from needing a data store;
    - whether `CLAUDE.md`'s closing step 2 should say that the handoff names
      only `main`'s commits, tags and pull-request numbers;
    - around 2027-01-17, one more dry-run report of the image pruning, then a
      one-line PR so the weekly run deletes.

## For the comparison

- **What the trial on GitHub's runners measured** (2026-12-22, ten replicates,
  from a throwaway branch, since deleted):

  | | Mac | arm64 runner | amd64 runner |
  |---|---|---|---|
  | Time per run, and per packing | 248 s, 27 s (six at a time) | 290 s, 44 s (four) | 287 s, 39 s (four) |
  | Outputs against the Mac's | | identical, 10 of 10 | all different |
  | Peak stress | 7.15 MPa, 4.7% | same | 7.04 MPa, 4.1% |
  | Modulus | 1.869 GPa, 6.7% | same | 1.875 GPa, 8.8% |

- **How sure 300 is:** the modulus needs about 260 replicates at the pooled
  scatter (7.8%), but ten and ten leave that between 150 and 570. If the two
  agree, 300 pass about 86% of the time, and only about 36% if the scatter is
  at its upper end. The lead was given the range and the 86%, not the 36%.
- **Time:** about 3.7 h on the Mac for the 290 replicates still to run, and
  about 7 h on an amd64 runner. A job there stops at 6 h, so it takes two in
  a row: stop `forge run` before the limit with `timeout`, which it handles as
  an interruption, pass the store on as an artifact, and run the same command
  again, which launches only what's missing.
- **The trial's amd64 runs aren't to be reused:** their records name a commit
  that no branch holds. The ten differences were seen before the number was
  fixed: the report has to say so.
- **Compute the amd64 results at the same commit as the Mac's code,** so both
  sides use the same analysis. `forge compare` says when they don't.

## Since the last handoff (what git doesn't show)

- **Approved in conversation:** GitHub's runners for amd64, and each unit's
  plan before it was built. The time step factor (0.3) and damping (0.4) were
  never confirmed in words, only by merging #43.
- **The study ran twice before #48,** in two data stores: packings, runs and
  exhibits were identical to the byte.
- **Three replicates understate the scatter.** The pilot gave 2.0% and 4.2%;
  ten gave 4.7% and 6.7%. Decision 0017's estimate of about 80 runs came from
  the pilot, and was too low.
- **One of M1's ten replicates has a much longer seating stage** than the
  others, and probably the lowest modulus (1.70 GPa). Not looked into.
- **Errata left as they are:** #44's description says that the Mac's TeX image
  isn't the pinned one. It is: `4817e449…` is the multi-architecture index
  that contains the pinned arm64 image. Decision 0011's 0.3 MPa "tensile
  strength" is `sigmaT`, the cohesion in shear.
- **Honest gaps:**
  - the comparison has never passed on real data: ten replicates are too few;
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
    `tests/unit/test_imports.py` (its `existing()` says why).
- **Leftovers:**
  - on the Mac: the arm64 images; the pinned amd64 environment image is gone,
    which settles that open item. The TeX image is listed under two digests;
  - the store holds 46 runs, 18 of them from the pilot's first attempt, before
    decision 0016;
  - the scratchpad's clones and the trial's stores are gone at the next
    reboot. Nothing depends on them;
  - the M1 status report `~/code/drafts/forge-yade-state-of-M1-latest.md`
    predates this session.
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

Proposed to the lead, not yet copied. The five of 2026-12-20 (#34) and the
five of 2026-12-21 (#41) are in this file's history. New ones:

1. **A correction:** `recipes/reproducibility-equivalence-test.md` treats a
   study's variations as independent. When replicate *k* shares its seeds
   across variations, that makes the interval too narrow. Average each
   replicate over the variations first (decision 0021,
   `analysis/agreement.py`).
2. Any stochastic simulation: on another architecture, the same seeds gave
   unrelated results, so pairing replicates by seed gains nothing. The same
   image digest on another arm64 machine repeated bit for bit (decision
   0021).
3. Any study: don't size a comparison from three replicates. Ten gave about
   twice the scatter here.
4. Python projects: tools and tests that list components by folder count one
   that holds only `__pycache__`, left by switching branches
   (`tests/unit/test_imports.py`).
5. Matplotlib only warns when a font lacks a character, and leaves it out:
   "s⁻¹" became "s ¹". Turn the warning into an error (`exhibits/`).
