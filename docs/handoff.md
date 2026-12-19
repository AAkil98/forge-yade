# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Closed:** 2026-12-19, by Claude (the day's second session; the lead
  called a break after #21 merged)
- **main:** 46b1bdd (#21, the packing method and decision 0009). This
  handoff's own pull request merges on top of it · **spec:** spec-v1
  (ed0c732), amended since by decisions 0003 to 0006 and 0008. Decision 0007
  amends the host contract; 0008 and 0009 amend the run-directory contract
- **Milestone:** M1, building. Done since the last handoff: `config/` and
  `forge check` (#20); the packing method, growth, with its schema and
  `packing.npz`'s arrays (#21, decision 0009). The lead has a written status
  of M1 from this session, kept outside the repo
- **In flight:** this branch, `m1/session-close-2026-12-19-2`, and its pull
  request: this handoff
- **Waiting on the lead:**
  - merging this branch's pull request;
  - where the Mac's data store lives (§7.8), needed by the runner unit.
    Until `forge.local.env` sets `FORGE_DATA_STORE`, `./forge check` stops
    before its container starts, as host.md §3 asks of every command but
    `forge test`;
  - whether to exempt `forge check` from needing a data store, with a
    decision record as 0007 did for `forge test` (Claude would);
  - how a study's override of a material value is credited: the run keeps
    the catalog entry's literature source, so a methods table (PAPER-5)
    would cite it for a value it didn't give. Refuse value overrides on
    materials, or record them in the description (Claude would refuse);
  - the M1 study's real values: a CPM material from the literature with its
    sources, the packing recipe, the protocol, numerical settings,
    replicates and key metrics;
  - copying this session's three YADE lessons to the knowledge base (below);
  - still open from earlier sessions: whether `CLAUDE.md`'s closing step 2
    should say that the handoff names only `main`'s commits, tags and
    pull-request numbers; whether to remove the 3 GB spike image
    `forge-yade-spike:ubuntu26.04`; around 2027-01-17, one more dry-run
    report of the image pruning, then a one-line PR so the weekly run
    deletes
- **Next**, in the order I'd take them:
  1. The packing code: `sim/packing.py` for the growth method, the runner
     for tests inside YADE in `forge test`, and the first simulation tests:
     a packing reaches its solid fraction, and the same seed repeats bit for
     bit (QUAL-2, REPRO-10). It settles what decision 0009 left open: a
     stopping rule that also ends when no spheres touch, and what happens
     when `makeCloud` can't place every sphere. Version 1 is still a draft,
     so the method's schema may change with it
  2. CPM and the specimen, `sim/contact_models/cpm.py`, with a test that a
     built specimen stays at rest. Watch the growth's overlaps: 2.4% of the
     smaller radius at a solid fraction of 0.60
  3. Uniaxial compression, its recorders and `sim/run.py`
  4. A minimal local runner and `forge run` (needs the data store)
  5. Smaller, any time before the gate: the third schema unit (results,
     exhibit provenance, `paper.toml`); the generated config and command
     references (QUAL-9); QUAL-11's list of tests that cite no requirement;
     import-linter rules (ARCH-1, ARCH-9); the Podman check (`host.md` §7,
     item 4, with `--integration`)

## Since the last handoff (what git doesn't show)

- **Approved in conversation:**
  - #20 as proposed: `config/` resolves a study's variations, and
    orchestration keeps seeds, run IDs and runs. A dotted path's first
    name is the part it sets; a parameter is set in one place.
  - The packing unit in two: a spike, then decision 0009 with the schemas
    (#21), then the packing code. The lead approved growth on the spike's
    evidence.
  - At the break, the lead agreed to merging #20 and #21. #21 was updated
    with `main` after #20 merged, and passed CI again before merging.
- **Checked in the pinned arm64 environment image on 2026-12-19,** on one
  thread (the spike; decision 0009 holds its table):
  - `randomDensePack`'s periodic branch compacts with a `FrictMat` whose
    friction angle is 0.5 rad, fixed in its code. Without `spheresInCell`,
    its compacted packing came out smaller than the box: 246 spheres of
    about 700;
  - `makeCloud` with `num` set spreads the radii evenly instead of drawing
    them;
  - every method repeated bit for bit with the same seed, in a new
    container;
  - the environment image has NumPy but no SciPy.
- **How the spike ran YADE:** `docker run --rm --network none <environment
  image by digest> yade -j1 -n -x <script>`, as `env/README.md` shows, with
  the scripts in the session's scratchpad, now gone. YADE's banner prints
  its random cookie there too.
- **Surprises:**
  - The relaxation's stopping rule, unbalanced force below 1e-3, never
    fired at a solid fraction of 0.55: the spheres stopped touching.
  - The examples' IDs can be recomputed on the host with plain `json` and
    `hashlib` (sorted keys, compact separators): the example files hold
    every field as validation dumps it. The schemas' ID check confirms them.
- **Approaches dropped:** `randomDensePack`, both branches, for packings;
  checking in `config/` that variations are distinct (the plan unit does it
  exactly, with run IDs); `forge check` without a study, checking every
  config (it would change the command table, an interface).
- **For the gate review (ARCH-3, by inspection):** every setting of the
  packing method is required in the recipe; only the thread count has a
  default (REPRO-5).
- **Leftovers on the Mac:** unchanged: the spike image; local builds
  `forge-yade-environment:dev` and `forge-yade-dev:dev` (about 7 GB
  together); the pinned images; Podman's VM (never started).
- Still true from before: run `git config core.hooksPath tools/hooks` on
  each new clone; only `-j1` runs repeat bit for bit; YADE logs carry a
  random cookie, so logs stay out of output checksums; use `iterPeriod`,
  not `realPeriod`; the knowledge base's master copy of `check_spec.py` is
  behind the repo's (the lead's call).

## Lessons for the knowledge base (decision 0004)

Proposed to the lead, not yet copied. Each is written in decision 0009, and
applies to any project that uses YADE 2026.1.0:

1. `randomDensePack` in a periodic cell compacts with friction fixed at
   0.5 rad, then crops a larger packing to the shape: rough faces and a
   loose shell. Growing spheres inside a fixed box gives flat faces and a
   chosen density.
2. `unbalancedForce` never falls below a tolerance when the spheres don't
   touch, so a relaxation loop that stops on it alone runs to its limit.
3. `makeCloud` with `num` set spreads the radii evenly over their range, so
   replicates differ only in the spheres' positions.
