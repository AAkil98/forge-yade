# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-19, by Claude (the day's third session; the lead
  closed it after #28 merged)
- **main:** 96f2135 (#28, uniaxial compression and its series). This
  handoff's own pull request merges on top of it · **spec:** spec-v1
  (ed0c732), amended since by decisions 0003 to 0006, 0008 and 0010.
  Decision 0007 amends the host contract; 0008, 0009 and 0011 amend the
  run-directory contract; 0010 adds the data store contract
- **Milestone:** M1, building. Done since the last handoff:
  - the data store contract and DATA-15 (#23, decision 0010);
  - `forge store init` (#24);
  - the packing code, and the simulation tests in `forge test`'s full
    tier (#25);
  - CPM and the specimen (#26);
  - uniaxial compression between platens (#27, decision 0011);
  - the protocol, `series.csv`'s recorder and `sim/run.py` (#28).

  The simulation side of M1 now exists. What's missing is the launcher
  that runs it.
- **In flight:** nothing but this handoff, which the lead asked to merge
- **Waiting on the lead:**
  - copying the YADE lessons to the knowledge base: the three from the
    last session, and four more (below);
  - whether to exempt `forge check` from needing a data store, with a
    decision record as 0007 did for `forge test` (Claude would). It's less
    pressing now that the Mac has a store;
  - how a study's override of a material value is credited: the run keeps
    the catalog entry's literature source, so a methods table (PAPER-5)
    would cite it for a value it didn't give (Claude would refuse value
    overrides on materials);
  - where the data stores are backed up, and how M1's amd64 runs reach
    `forge compare`, each with its own record. Claude would settle backups
    before M3, which §13.2 allows;
  - still open from earlier sessions: whether `CLAUDE.md`'s closing step 2
    should say that the handoff names only `main`'s commits, tags and
    pull-request numbers; around 2027-01-17, one more dry-run report of the
    image pruning, then a one-line PR so the weekly run deletes
- **Next**, in the order I'd take them:
  1. **5a, planning:** a study into runs, with seeds derived from the
     study's (REPRO-3), packing and run IDs, and `forge plan` listing runs
     as new, done, stale or failed. This is plain Python, with no YADE.
  2. **5b, the launcher.** A decision record comes first. It covers:
     - YADE's command line for `sim/run.py` and for packings, neither of
       which has one yet;
     - how failures reach the launcher: a `FailedError`'s reason, step and
       message; exit status 134 as `non-finite` (see below); any other
       exit as `error`.

     Then the code:
     - claims and completion (run-directory.md §3 and §4);
     - `provenance.json` and `failure.json`;
     - packing provenance with its checksum, so a run checks its packing by
       checksum as well as by ID (ARCH-2);
     - `forge run`.

     Its tests include a blow-up, in a separate YADE process (EXP-11), and
     R2 across two processes.
  3. **The M1 study's values.** The lead decided that they come from the
     literature. Claude researches CPM values for cellular concrete,
     with their sources, and proposes them for approval. The packing
     recipe, protocol, numerics, replicates and key metrics come with
     them.
  4. Then, as the lead's M1 status lists them:
     - the third schema unit;
     - analysis;
     - exhibits and the demo paper;
     - `forge compare` on amd64;
     - the regression reference;
     - criterion 5's measurements. Checkpoint resume can now be tried with a
       throwaway script.

     And the smaller items: QUAL-9's references; QUAL-11's uncited tests;
     import-linter rules; the Podman check.

## Since the last handoff (what git doesn't show)

- **Approved in conversation:**
  - The lead set the Mac's data store at `~/data/forge-yade`. They then
    asked that stores be a first-class interface instead of an
    afterthought: decision 0010, keeping DATA-15's MUST, with the contract
    page `docs/interfaces/data-store.md`.
  - M1's material values come from the literature (the lead's decision).
  - A mypy override ignores YADE's missing types, instead of stubs (the
    lead's choice; `pyproject.toml` cites it).
  - Unit 4 was split into a record (#27) and the code (#28). The lead
    approved platens over moving end layers, and the 0.5% tolerance of
    QUAL-2's stress check, by merging decision 0011.
  - At the lead's request, Claude removed the spike image and the local
    `:dev` builds. The quick tier still passed on the pinned images.
- **On the Mac, outside git:**
  - `~/data/forge-yade` is a data store: `./forge store init` made it,
    with `created` at 2026-12-19T21:19:54Z;
  - the gitignored `forge.local.env` sets `FORGE_DATA_STORE` to it;
  - `./forge check <study>` now reaches its container.
- **Checked in the pinned arm64 environment image on 2026-12-19,** on one
  thread:
  - CPM records each bond's starting distance (`refPD`), so a specimen
    built from an overlapping packing stays at rest to the bit. The growth
    packings' 2.4% overlaps are harmless;
  - bonds are exactly the pairs within `interaction_radius` times the
    radii's sum;
  - **a NaN in CPM's contact law aborts YADE** ("Verification
    `!isnan(sigmaN)` failed", then `terminate`), with exit status 134.
    Positions checked every 10 steps never showed a NaN first, and output
    that isn't flushed is lost;
  - a platen–sphere contact (`Ip2_FrictMat_CpmMat_FrictPhys`) has a normal
    stiffness of the harmonic mean of the two Young's moduli times the
    radius, so at most twice the material's modulus times the radius, and
    the smaller friction angle;
  - spheres reach past the recipe's box by 0.05 mm in a 50 mm cube and up
    to 0.4 mm in a 20 mm one, so small specimens have a long seating stage;
  - at rest, the platens' stress and the contacts' are 0.05% to 0.06%
    apart, and more relaxation doesn't close the gap;
  - `np.savez` writes the same bytes for the same arrays, and YADE exits
    with the script's `sys.exit` status;
  - timings at `-j1` on arm64:

    | Specimen | Packing | Compression |
    |---|---|---|
    | 30 mm cube, 227 spheres | 4 s | |
    | 40 mm cube, 538 spheres | 10 s | to just past the peak at a strain rate of -1/s: 10 s |
    | 50 mm cube, 1051 spheres | 20 s | to half the peak: 13 s |

    The 19 simulation tests take 48 s to 58 s in CI.
- **How the probes ran:**
  - `docker run --rm --network none`, with the repo mounted read-only at
    `/forge/repo` and the scripts at `/probe`, on the dev image by digest,
    running `sh -c 'cd /tmp && yade -j1 -n -x /probe/<script>.py'`;
  - to import pytest or the test helpers inside YADE, add the tools venv's
    `site-packages` to the end of `PYTHONPATH`. Replacing it drops
    `/opt/forge/site`, with pydantic;
  - Ruff on a read-only mount needs `RUFF_CACHE_DIR` set to a writable
    folder;
  - `Vector3` is imported from `yade`, not `yade.wrapper`.
- **Surprises:**
  - The CPM abort above. Blow-up detection moves to the launcher.
  - Read literally, `stop_after_peak` would end a test at its first row,
    since 0 is not below a fraction of 0. Hence "strictly" in decision
    0011.
- **Approaches dropped:**
  - an in-process non-finite check for CPM runs: it would be dead code;
  - moving end layers, platens at the recipe's box, and frictionless
    platens (decision 0011's alternatives).
- **Honest gaps, for 5b:**
  - R2 is tested within one process only;
  - a run checks its packing's ID but not its checksum;
  - no test covers a blow-up;
  - `sim/run.py` has no command line.
- **For the gate review (ARCH-3, by inspection):** `sim/` holds two
  geometry constants for the platens: their span, three times the
  specimen's width and depth, and their half-thickness, the largest
  radius. Both are justified in decision 0011 and the code as not changing
  results. The platens' density is YADE's default; it has no effect on
  fixed bodies.
- **Leftovers on the Mac:** the pinned images; Podman's VM (never
  started). The spike image and the `:dev` builds are gone.
- Still true from before:
  - run `git config core.hooksPath tools/hooks` on each new clone;
  - only `-j1` runs repeat bit for bit;
  - YADE logs carry a random cookie, so logs stay out of output checksums;
  - use `iterPeriod`, not `realPeriod`;
  - the knowledge base's master copy of `check_spec.py` is behind the
    repo's (the lead's call).

## Lessons for the knowledge base (decision 0004)

Proposed to the lead, not yet copied. All apply to any project that uses
YADE 2026.1.0, and each is written in the repo where it applies:

1. `randomDensePack` in a periodic cell compacts with friction fixed at
   0.5 rad, then crops a larger packing to the shape: rough faces and a
   loose shell. Growing spheres inside a fixed box gives flat faces and a
   chosen density (decision 0009).
2. `unbalancedForce` is NaN when nothing touches, and never falls below a
   tolerance when the spheres don't touch. A relaxation loop that stops on
   it alone runs to its limit (`sim/packing.py`).
3. `makeCloud` with `num` set spreads the radii evenly over their range,
   so replicates differ only in the spheres' positions (decision 0009).
4. CPM bonds record their starting distance. A specimen built from an
   overlapping packing is at rest exactly, so overlaps need no relaxing
   first (`sim/specimen.py`, `sim/contact_models/cpm.py`).
5. A NaN in CPM's contact law aborts the YADE process with exit status 134.
   A script can't catch a CPM blow-up; whatever starts YADE must read the
   exit status (`sim/protocols/uniaxial_compression.py`).
6. YADE exits with the script's `sys.exit` status, so pytest can run
   inside YADE and report to CI (`env/README.md`).
7. Platens of `FrictMat` against CPM spheres get a normal stiffness of at
   most twice the material's Young's modulus times the radius, however
   stiff the platens are (`cpm.py`).
