# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-21, by Claude, at the lead's request after #40
  merged
- **main:** 8c68081 (#40, analysis and `forge results`). This handoff's own
  pull request merges on top of it · **spec:** spec-v1 (ed0c732), amended
  since by decisions 0003 to 0006, 0008, 0010 and 0012 to 0015. Decision
  0007 amends the host contract; 0008, 0009, 0011 and 0012 amend the
  run-directory contract; 0010 adds the data store contract, which 0013
  amends
- **Milestone:** M1, building. Done since the last handoff:
  - the M1 material, `aac-500-cpm`, and its pilot study, `m1-pilot`
    (#35);
  - decision 0013: the results format, one folder per results ID (#36);
  - decision 0014: the run fingerprint counts only the schemas the
    simulation code imports (#37);
  - exhibit provenance and `paper.toml` (#38);
  - decision 0015: the import rules, checked by import-linter, and the
    arrows `analysis → provenance` and `cli → provenance` (#39);
  - metrics, results and `forge results` (#40).

  M1 can now run a study and compute its results. What's missing is the
  pilot's runs, then exhibits, the paper, `forge compare` and the
  regression reference.
- **In flight:** nothing but this handoff
- **Waiting on the lead:**
  - where the data stores and `~/code/drafts/` are backed up. The lead
    expects a git repo for reports and drafts. Backups become pressing
    tomorrow, when the pilot fills the Mac's store;
  - after the pilot: the rate tolerance, that is, how close the fastest
    rate's metrics must be to the next slower rate's for the study to adopt
    it;
  - whether the modulus fit needs more than two rows in its band. A floor
    would act as a tolerance, so Claude left it at what a line needs (#40);
  - copying this session's five lessons (below) and the previous session's
    five to the knowledge base;
  - still open from earlier sessions:
    - how a study's override of a material value is credited;
    - whether to exempt `forge check` from needing a data store;
    - removing the amd64 environment image from the Mac (3.06 GB);
    - whether `CLAUDE.md`'s closing step 2 should say that the handoff
      names only `main`'s commits, tags and pull-request numbers;
    - around 2027-01-17, one more dry-run report of the image pruning, then
      a one-line PR so the weekly run deletes
- **Next**, in the order I'd take them:
  1. **The pilot, on 2026-12-22** (the lead's choice: not the night of the
     21st). `./forge run m1-pilot` on the Mac: 18 runs from 3 packings,
     estimated at about 3 core-hours in all; then `./forge results
     m1-pilot`. It answers whether CPM's values overshoot f_c, whether the
     seating stays below the modulus band's 15 %, the scatter between
     replicates, and the cost per run.
  2. Then, finishing M1:
     - exhibits and the demo paper, with the TeX image;
     - `forge paper check`;
     - `forge compare` and the amd64 run;
     - the regression reference, with the R2 check moved onto its run;
     - criterion 5's measurements.

     And the smaller items:
     - QUAL-9's references;
     - QUAL-11's uncited tests;
     - the Podman check;
     - Ctrl-C through `./forge run` in a real terminal;
     - in run-directory.md §3, the broken claim's name (its last heartbeat)
       and its `taken-over` file, as #33 built them.
  3. **After M1: a long brainstorming session** (the lead's decision, see
     below).

## Since the last handoff (what git doesn't show)

- **The project's direction, decided by the lead on 2026-12-21:**
  - **Finishing M1 comes first.** After it, the lead wants a clean, long
    session to brainstorm the enlarged scope and prepare three specs:
    - **the studies specification**, starting with cellular concrete;
    - **a graphical interface.** The lead requires one, for personal
      reasons. It overturns non-goal NG2, so it needs a decision record;
    - **machine learning**, so that the data DEM runs generate isn't
      wasted, for example surrogate models that speed up calibration.
  - **No lab data.** The lead has no access to lab data or CT scans:
    targets will always come from public sources (literature, journals).
    This answers §7.8's question 2 and settles RISK-3 for now; the spec is
    updated at M1's end (ROAD-1).
  - Claude's reading, given to the lead: the foundations are strong where
    they're built (run IDs, provenance, fingerprints, pinned environment,
    CI on both architectures, versioned formats, enforced import rules),
    but unproven until M1's pass criteria pass: a real study through to a
    paper, and results that agree across architectures.
  - Claude's suggestions, not yet decided:
    - the interface is a front end over the same package functions and
      config files, and results never depend on it, as with notebooks
      (ARCH-6). Desktop or browser, and before or after the first paper,
      are open; a browser interface would change the host contract;
    - machine learning likely after M4, with its libraries in the
      environment by decision record, and deterministic training.
  - The lead finds the research report and notes in `~/code/drafts/`
    valuable for drafting the studies spec. Claude suggested drafting it
    there, as the main spec was, alongside a short questionnaire for the
    lead.
- **Approved in conversation:**
  - the AAC-500 material values and targets, as proposed (#35);
  - the results format: two PRs (#36, #38), results that never change,
    and compressive metrics as positive magnitudes (decision 0013);
  - the fingerprint fix before #38 (decision 0014);
  - the modulus: a least-squares slope between 15 % and a third of the
    peak; the two new arrows rather than moving `machine()` (decision
    0015); two PRs (#39, #40);
  - deleting every remote branch but `main` (11, each the head of a merged
    PR), and the two local leftovers;
  - `main`'s ruleset (id 30159530): pull requests only, squash only, both
    CI checks, the branch up to date, linear history, no force push or
    deletion, no bypass. And the repo settings: squash merges only,
    merged branches deleted automatically, the PR title as the squash
    commit's title.
- **Checked in the pinned environment on 2026-12-21:**
  - **CPM in YADE 2026.1.0 is the reduced model:** contacts never damage
    in compression. In tension a contact peaks at `young ×
    epsCrackOnset`, whatever `sigmaT`, which is the initial cohesion in
    shear (probe: the same peak at `sigmaT` 1e5 and 1e7 Pa).
  - `Law2_ScGeom_CpmPhys_Cpm.epsSoft = -3e-3` capped compression flat at
    −3.0043 MPa, about `young × epsSoft`, although `relKnSoft` was 0.3.
    It's off by default; turning it on needs a decision record, and it's
    the first remedy if the pilot overshoots f_c.
  - `cohesiveThresholdIter` defaults to 10; `dmgTau` and `plTau` to −1
    (inactive).
- **Surprises:**
  - The research's hard read: with the approved values, a ratio seen in
    decision 0011's spike predicts f_c of about 8 MPa, twice the
    3.94 MPa target. The pilot will tell.
  - Writing ARCH-9's check found that it had never existed, and that
    `cli.py` already imported `provenance` (decision 0015).
- **Errata left as they are (QUAL-10):** decision 0011's context calls its
  0.3 MPa a "tensile strength"; in CPM it was `sigmaT`, the cohesion in
  shear.
- **Honest gaps:**
  - no metric has been computed from a real curve yet;
  - `main`'s ruleset hasn't been tested by a direct push, which it forbids;
    this handoff's PR is its first real use;
  - a results write interrupted mid-way leaves a hidden folder in
    `results/<study>/` until cleaned (DATA-4);
  - results are per environment, since run IDs include it: that answers
    part of §7.8's question 4, but the spec isn't edited;
  - still from before: Ctrl-C through `./forge run` with Docker's `-it`;
    SLURM and NFS wait for M3; the R2 check runs a made-up study.
- **For the tests:** `tests/unit/stores.py` makes complete runs with
  made-up curves (`complete_run`, `series`); the analysis and CLI tests
  share it.
- **Leftovers:**
  - on the Mac: the pinned images, the amd64 environment image, a TeX Live
    image (9.3 GB), Podman's VM, never started; the data store
    `~/data/forge-yade`, still empty;
  - outside the repo: the research report `~/code/drafts/reports/CPM
    values for cellular concrete.md` and its four notes in
    `~/code/drafts/research_notes/`, not in git. The PDFs and probe
    scripts in the scratchpad are gone at the next reboot;
  - on GitHub: nothing but `main`.
- **Still true from before:**
  - run `git config core.hooksPath tools/hooks` on each new clone;
  - only `-j1` runs repeat bit for bit;
  - YADE logs carry a random cookie, so logs stay out of output checksums;
  - use `iterPeriod`, not `realPeriod`;
  - a NaN in CPM's contact law aborts YADE; the launcher records it as
    `non-finite`;
  - spheres reach past the recipe's box by 0.05 mm in a 50 mm cube and up
    to 0.4 mm in a 20 mm one, so small specimens have a long seating stage;
  - amd64 and arm64 diverge on 20 mm cubes; criterion 4 is M1's main risk;
  - timings at `-j1` on arm64:

    | Specimen | Packing | Compression |
    |---|---|---|
    | 30 mm cube, 227 spheres | 4 s | |
    | 40 mm cube, 538 spheres | 10 s | to just past the peak at a strain rate of -1/s: 10 s |
    | 50 mm cube, 1051 spheres | 20 s | to half the peak: 13 s |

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
  - the M1 status report the lead edits by hand is
    `~/code/drafts/forge-yade-state-of-M1.md`; refreshed reports go beside
    it as `-latest.md`.

## Lessons for the knowledge base (decision 0004)

Proposed to the lead, not yet copied. Each is written in the repo where it
applies:

1. YADE: CPM in 2026.1.0 is the reduced model. Contacts never damage in
   compression, `sigmaT` is the cohesion in shear, a contact's tensile
   peak is `young × epsCrackOnset`, `epsSoft` caps compression flat, and
   contacts made after `cohesiveThresholdIter` (10) aren't cohesive
   (`catalog/materials/aac-500-cpm.toml`, `schemas/catalog.py`). It
   belongs beside `performance/debugging-yade-packings-and-cpm.md`.
2. Any project: fingerprint the code that produces results over the files
   it imports, found by reading import statements with `ast`, so adding
   an unrelated module changes no ID (decision 0014,
   `provenance/fingerprint.py`).
3. Any project: test that the import-linter contracts say exactly what
   the spec's dependency diagram says, and that a copy of the package with
   a planted break of each kind fails them (decision 0015,
   `tests/unit/test_imports.py`).
4. Any project: when the agent works through the lead's credentials,
   protect `main` with a ruleset that has no bypass; otherwise only the
   agent's instructions keep it off `main` (`CLAUDE.md`, Git).
5. Any project: squash merges make `git branch -d` refuse merged branches.
   Compare the branch's tip with its merged pull request's head before
   `git branch -D` (`CLAUDE.md`, Git).
