# Handoff

Rewritten at the end of every session (AGENT-2, decision 0002). Its git
history is the session log.

- **Updated:** 2026-12-28, by Claude, at the session's close
- **main:** 906351a (#85) · **spec:** spec-v1 (ed0c732),
  amended since by decisions 0003 to 0006, 0008, 0010, 0012 to 0015 and 0021 to
  0024. Until it's updated, 0029 overrides its §12, and 0030 what it says about
  CI (QUAL-5, QUAL-8, QUAL-12, §10.5). The host contract is amended by 0007,
  0018 to 0021 and 0025; the run-directory contract by 0008, 0009, 0011, 0012,
  0016, 0022, 0026, 0027, 0032, 0033 and 0035; the data store contract (0010) by
  0013. New: the commands contract, `docs/interfaces/commands.md` (0036, 0037)
- **Active branch:** `m2/handoff`, with this file only, cut from 906351a. No unit
  is under way: start the next one from `main`
- **On `main`, the app's tests fail** on GitHub's Mac and Windows machines since
  #85. The tests are wrong, not the app: see "Start here"
- **Milestone:** M1 is built, and all five of its criteria pass. Only the spec
  update keeps it open. M2 has its specification, compression as a plugin,
  snapshots, and a window that starts studies, follows them and stops them.

## Start here

1. **M2 delivers version 1 of a desktop app,** so that people who use DEM can
   adopt forge at once for what they already do. It isn't done until the
   graphical interface is complete (the lead, 2026-12-26). The lead hopes for
   something working by about 2027-01-01: a tool that people can use, not a demo
   for its own sake. The spec's §12.2 is no longer M2's plan.
2. **Machine learning waits for version 2,** under the name *prediction*, with
   design briefs and learning from lab results (decision 0028). Its first
   question is still open: what does it learn, and what does it predict? Claude
   suggested that it learn to stand in for the simulation, from a material's
   values to what the test measures. The lead hasn't answered that.
3. **Coding starts now** (decision 0029), from
   `docs/spec/graphical-interface.md`.
4. **Don't touch `docs/spec/project.md` until the lead says go.** That includes
   proposing to lift the hold. Until then its §12 is out of step, and section 6
   of the interface's spec lists the edits it needs. Its update then closes M1,
   tagged `spec-v2`, and anything of M1's that remains moves to M2.

**The window comes first now** (the lead, 2026-12-27, decision 0034). The lead
expected the interface to be under way already, and found that the work before it
showed nothing. So keep what can be seen moving. The order is the window,
bending, the strain inside, calibration.

**The window's first two parts are done** (decision 0034's point 4). It opens any
simulation, starts a study, says how long that should take, follows it live, and
stops it or leaves it to finish: #82 to #85, decisions 0034 to 0037.
`app/README.md` says how to use it.

**First, repair the app's tests on GitHub.** A small unit, proposed at the close and
not yet approved. #85 was merged before Claude had passed on that two of its checks
had failed, and `main` doesn't require them. Both faults are in
`app/tests/test_start.py`, and both were confirmed on the Mac:

- **`test_it_says_how_long_a_study_should_take_before_it_starts`** asks for four
  simulations at once. GitHub's Mac has three cores, and the dialog offers no more
  than there are. Have the test say how many cores there are;
- **the type check for Windows** finds no `os.killpg` and no `signal.SIGKILL` there.
  `mypy --platform win32` shows the same on any computer, in seconds. The tests come
  after it in the workflow, so **on Windows nothing of #85 has been tested yet**: more
  may turn up;
- **worth adding to `tools/app-tests.sh`:** that type check, for all three systems.

**Then the window's third part: a study's results** (the interface spec's §2.2): every
specimen's curve, each variation's mean and scatter, and lab numbers beside them if
there are any. It isn't proposed yet. To settle first:

- `forge results` only answers in words, and writes the results' files (decision
  0013). The app needs its answer in JSON, with a schema and a place in the commands
  contract (APP-30);
- curves of several specimens in one picture are new to `curve.py`.

**What the window can't do yet,** beside that (0037 has more):

- pick up a study that still runs when it's opened again. Starting that study again
  shows it, since its simulations are then *run by another forge*;
- compare the memory that a study needs with what Docker has (8 GB on this Mac). Ten
  of `benchmark`'s at once need 20 GB;
- say well how long many at once take: it goes by how long each took before. With more
  going on, 20 s became 33 to 36;
- read projects of the user's own: the studies are the repo's (APP-34).

**To try the window with real simulations,** without the real store:
`~/code/drafts/forge-yade-window-trials-2026-12-28/`. `trial.py` starts, stops, closes
or kills, and takes pictures. `faults.py` puts 17 faults in and says which the tests
catch. Three finished runs to open are in
`~/code/drafts/forge-yade-window-runs-2026-12-27/`, with `look.py`, which takes
pictures in light or dark. **Look at the pictures after any change to what's shown:**
twice now they showed a fault that the tests had missed.

**The strain inside the specimen waits until after bending,** as a decision of
its own. It was proposed on 2026-12-26, and **its two questions have no answer
yet:**

1. **Measure over the middle half of the height?** Claude recommends it. On M1's
   ten runs, from their snapshots, the place hardly matters:

   | Where the strain is measured | Stiffness | Scatter |
   |---|---|---|
   | between the platens, as today | 1.87 GPa | 6.7% |
   | inside, the middle half | 2.79 GPa | 1.1% |
   | inside, the middle third | 2.80 GPa | 1.5% |
   | inside, the middle 80% | 2.79 GPa | 1.3% |
   | inside, two levels, like an extensometer | 2.79 GPa | 1.3% |

2. **Add the new result to the regression reference?** `forge compare` refuses
   two sets with other results (0032), so the reference needs the column, and
   changing it takes the lead's explicit approval. The three results it has must
   come out the same to the byte. If they don't, stop and say so. The margins
   don't change.

What was proposed:

- **only compression's plugin changes:** a measure, `axial_strain_inside`, and a
  result, `elastic_modulus_inside`, fitted over the same stresses as today's. The
  strain is the slope of the spheres' vertical displacement against their height
  at the start. What's there today stays, and so do the demo paper's numbers;
- **checks:** in a specimen stretched evenly, the strain inside is the one
  imposed (APP-18; a trial gave exactly that). M1's ten runs give the same
  existing columns to the byte;
- **to document:** after the peak it depends on where the specimen cracks, so
  only what's before the peak is used. EN 12390-13 and EN 1352 each have a
  clause on the gauge length, but their text is behind a paywall, so nobody has
  checked what they ask for;
- **the cost is nothing to speak of:** 0.11 ms a row, against 108 ms for the
  steps between two rows.

**Then the demo's ten runs are made again,** once, in the real store, and its
exhibits rebuilt: a unit of its own. Until then every stored run is stale and
`forge paper check demo` fails. Nothing in CI minds. Don't launch
`m1-cube-compression` into the real store before that. The window now lists that
study like any other, and starts it in the store that `forge.local.env` names. The
lead was told.

**Worth knowing:**

- **the scripts behind these numbers** and 0033's are in
  `~/code/drafts/forge-yade-m2-measurements-2026-12-26/`. Its README says how to
  make the ten runs again without touching the real store (8 min), and
  `same_bytes.py` compares them. With one more column in `series.csv` it has to
  compare the others by column;
- **no one has opened a snapshot in ParaView yet** (APP-26, by M2's end). One
  run's are in `~/code/drafts/forge-yade-snapshots-2026-12-26/`, for the lead to
  try. VTK's own reader, which ParaView uses, reads them all;
- **APP-37's whole-path check isn't written:** that neither script can reach the
  network or the user's other files. It needs the sealed engine as the app
  starts it. The contract's §8 lists what a stranger's plugin still needs.

**Alongside, the Windows trials** (§4.5's question 1). The lead has to be at
that computer. Claude offered to prepare a short list of commands to run there,
and hasn't yet. They have to be answered before the window starts a study on
Windows (0034). Until then the app says there that it can't.

**How the lead likes to work on a spec:** one question at a time, in plain
words, with a recommendation and what it costs. Nothing is drafted until its
questions are settled.

**Not shown yet:** the app on a real Windows or Linux computer. Its tests pass on
GitHub's, which draw without a graphics chip.

## What was decided on the app, beyond its spec

- **Ideas the lead turned down.** Don't propose them again:
  - building YADE for Windows or the Mac itself: too risky;
  - an app that only shows results, with simulations to install later: people
    want it working from the start;
  - anything that serves the Mac only, since most people use Windows;
  - leaving calibration to a second version;
  - naming a material or a kind of test in the app's code.
- **How long a study should take** comes from the same study's finished simulations
  on this computer (the lead, 2026-12-28), and is a rough guess from its file without
  them.
- **Electron was the first proposal.** The lead raised VTK, and the choice
  became Python with Qt and VTK. Electron stays as the fallback.
- **The lead has a Windows computer** for the trials of the interface spec's
  §4.5. Nothing has been tried on Windows, WSL or Podman yet.
- **VTK's speed trial passed** on the Mac (the interface spec's §5.4). Its
  script, results and pictures are in
  `~/code/drafts/forge-yade-vtk-trial-2026-12-25/`, to run again on the Windows
  computer. What it had installed is deleted.
- **CPM can be calibrated by a rule,** in throwaway trials:
  `~/code/drafts/forge-yade-calibration-trials-2026-12-25/`. Against 3.94 MPa
  and 1.56 GPa it gave 3.91 MPa and 1.54 GPa, on six packings it wasn't fitted
  on:
  - stiffness has to be measured inside the specimen. From the platens it came
    out about a third too low, because they settle onto uneven faces;
  - bending isn't tested. By a rough estimate it would come out about 40% too
    weak. The bending plugin will measure it, so no throwaway trial is needed.
- **What building it does to stored runs:** the plugin, the snapshots and the
  strain inside each change the simulation code, so runs made before them are
  stale.

## The spec update that closes M1 (on hold)

One pull request with a decision record, for the lead to review. Keep it to what
closing M1 needs:

- **Corrections:**
  - ENV-4 in Appendix A: planning doesn't "refuse" mixed environments, since a
    plan has only one, and runs from another don't count;
  - EXP-10: the runner also uses pydantic, not only the standard library.
    Appendix A's check of its imports doesn't exist yet: write it with the
    update;
  - §10.5's CI times are out of date: see "CI and the quick tier". Nothing
    enforces QUAL-5's 15 min. QUAL-8's "every pull request" is out of date since
    #65: CI checks each commit once;
  - minor: the regression reference was made at a commit that isn't on `main`
    (note it in 0024); 0009 cites CAL-6 for CAL-7; §5.3's layout; and
    `catalog/packings/cube-50mm.toml` points to this file, which is rewritten.
- **Additions:** CONCEPT-1's glossary lacks claim, launcher, attempt,
  fingerprint, key metric, margin, platen and seating. Criterion 4's result
  isn't in the spec, and RISK-4 still awaits it.
- **Moves to M2:** ENV-7's second half. Nothing records a study's actual
  computing needs: run times are stored, peak memory isn't.
- **The roadmap:** §12.2 lists what M1 built already, and EXP-4 is in no
  milestone. How much of §12.2 to rewrite depends on M2's new purpose.
- **Risk ratings, the lead's to approve:** the gate reader would raise 1, 2
  (explicit pores), 3, 6 and 8, lower 7 for runs, and add two: CPM's runs can't
  resume, and M1's packing recipe fails with finer spheres.
- **From before:** §7.8 and RISK-3 say that targets come from public sources
  (the lead, 2026-12-21); §1's numbers on sphere size are to be replaced: see
  "For the studies spec".

## How M1's criteria were met

- **An independent, read-only agent** read `main` at 5e579c5 on 2026-12-24. Its
  verdict: all five criteria hold, and M1 can close once QUAL-5's commit hook
  exists. It does since #71. The agent recomputed criterion 4 from the stored
  runs, with the same result.
- **Criterion 1,** on `main` at af9bce6: the README's two blocks of commands,
  run word for word with an empty home folder, went from `git clone` to the
  paper's PDF in 10 min. All 10 packings and 10 runs came out identical to the
  originals, and so did the figure and the value. The images were already on the
  Mac, so their first download wasn't tested. Only the way tests are run has
  changed since, so Claude sees no need to repeat it.
- **Criterion 2:** `forge paper check demo` passes. The exhibits were rebuilt
  twice, and neither the value nor the figure changed by a byte.
- **Criterion 4:** see "The comparison with amd64". **Criterion 5:** see "For
  the benchmark".
- **The integration tier** passed at af9bce6, on the Mac and on Linux. QUAL-5
  asks for it at each milestone gate: `./forge test --integration` on the Mac,
  and its workflow, started by hand, for Linux. Docker only: Podman waits for a
  machine that needs it (decision 0025).
- **28 requirements are cited by no test,** all for later milestones. A citation
  shows that a test exists, not that it covers what Appendix A promises: #67
  checked the first only, and the gate reader found the gaps that #71 filled.

## CI and the quick tier

- **Since decision 0030,** a branch that changes only documents gets the quick
  tier in CI. The first such push, this handoff's, took 65 s on arm64 and 77 s
  on amd64, against 9 to 13 min. The log says that the YADE tests were left out.
- **Auto-merge is on** (the lead, 2026-12-26). The lead's approval of a pull
  request is still needed before turning it on for that one:
  `gh pr merge <number> --auto --squash`.
- **The quick tier takes 28 s on the Mac,** down from 58: its tests run in six
  processes (#73). About half of the tests' time goes to reading the repo
  through Docker's file sharing: on a copy inside the container they took 9.6 s
  instead of 20. Not done, since it would test a copy.
- **A CI job's time,** measured on ten commits, before and since #73 and #74:

  | Part | arm64 | amd64 |
  |---|---|---|
  | Start up and download the image | 0.6 min | 0.6 min |
  | Checks and plain tests | 0.9, now 0.4 min | 1.0, now 0.4 min |
  | Simulation tests | 2.4, now 0.7 min | 2.1, now 0.7 min |
  | Regression test | 5.1 to 5.7 min | 4.5 to 9.3 min |

  The slowest job took 14.9 min, of QUAL-5's 15. #74's own took 8.8 and 7.5. The
  same slow runner should now take about 13.
- **With snapshots,** #81's jobs took 8.9 min on arm64 and 12.6 on amd64. The
  regression test took 5.6 and 8.5 of them, both within the ranges above. On the
  Mac it went from 153 to 163 s.
- **#85's jobs** took 8.4 min on amd64 and 9.4 on arm64, and the app's tests about a
  minute on each system.
- **A commit that touches `app/` takes about 70 s** in the hook: the app's tests are now
  about half of that, most of it opening windows. With a process for each test file, side
  by side, they take 19 s.
- **The regression test is over half of a job.** It uses all four CPUs, and its
  spread on amd64 explains nearly all of a job's. A second one of the same size
  won't fit in 15 min on a slow runner. A job for each regression study would
  solve it, but changes the checks that `main` requires, and §10.5.

## Waiting on the lead

- the two questions on the strain inside, above: not needed before bending;
- the go for repairing the app's tests, above;
- whether `main` should require the app's tests (0034). Claude recommends it, all the
  more since #85 was merged with two of them failing. But the workflow has to change
  first, in a small unit: it runs only for a push that touches the app, so any other
  pull request would wait for it without end;
- opening one run's snapshots in ParaView, above;
- the go for the project spec's update;
- the trials on their Windows computer, before the window starts studies there;
- **for the app, not urgent:** someone who knows DEM, had no part in forge-yade
  and can take the success test, ideally on Windows; before the public release,
  applying to the SignPath Foundation and joining Apple's developer programme;
- whether to post the bug report on YADE's checkpoints, drafted in
  `~/code/drafts/yade-bug-cpmphys-not-saved.md`. Posting is public;
- which lessons to copy to the knowledge base: see the end of this file;
- the size of §6.2's density sweep, if M2 keeps it: 42 runs are too few for a
  2% margin at 3% scatter;
- how a study's override of a material value is credited;
- whether to exempt `forge check` from needing a data store;
- around 2027-01-17, one more dry-run report of the image pruning, then a
  one-line pull request so the weekly run deletes.

Set aside by the lead, so don't raise them: **a backup of the data stores**
(2026-12-24). `~/data/forge-yade` holds the only copy of the runs behind the
committed exhibits, so look twice before deleting anything there.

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
- **It matters for later studies:** larger or finer specimens can't
  use M1's recipe as it is, and calibrated values hold only for the packing
  density they were calibrated at (CAL-6). Settle the density first. M1's own
  318 packings all settled.
- **Run it on power,** with macOS's low power mode off (`pmset -g`, `powermode
  0`), and nothing else running. This Mac turns it on when on battery, which is
  the likely reason runs drop from 1200 to 750 steps/s.

## For the studies spec (parked)

- **When (decision 0029):** its calibration part after the bending plugin,
  before the Calibrate screen. The rest waits until the interface is complete.
  The interface spec's §2.7 leaves it two questions: how far CPM's rule holds,
  and what to do if bending comes out wrong.
- **Claude's suggestion, which the lead hasn't answered:** one study only, AAC
  of 506 kg/m³ as a solid without voids. The question about other densities
  would move to a later section.
- **Where the draft has fallen behind** (read on 2026-12-26):
  - it uses all three lab numbers at 506 kg/m³ to set values, so none is left to
    check with. The interface spec's example of a check is bending. The lead
    approved bending as a target on 2026-12-23, before that: ask again;
  - it lets the friction angle set the ratio of compression to tension, and the
    interface spec's §2.5 lets `sigma_t`. Neither has been tried in bending;
  - its §1.6 has older numbers on voids and sphere size than those below.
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

- **Three replicates understate the scatter.** The pilot gave 2.0% and 4.2%;
  300 gave 3.8% and 8.5%, for the peak stress and the modulus.
- **Errata left as they are:** #44's description says that the Mac's TeX image
  isn't the pinned one. It is: `4817e449…` is the multi-architecture index
  that contains the pinned arm64 image. Decision 0011's 0.3 MPa "tensile
  strength" is `sigmaT`, the cohesion in shear.
- **Honest gaps:**
  - the curve after the peak still depends on rate and damping, and the
    material is 1.8 times too strong (decision 0017). Both were planned for M2;
  - CPM's contacts never damage in compression in the pinned YADE. `epsSoft`,
    off by default, is the first remedy, by decision record;
  - `main`'s ruleset hasn't been tested by a direct push;
  - nobody has run the app on a real Windows or Linux computer;
  - the window hasn't followed a run at M1's normal speed, about 4 minutes, only the
    regression study's, which take 20 to 35 s;
  - that a study outlives the app (APP-31) was tried by hand on the Mac, and is tested
    with a stand-in for forge, not yet with real simulations on each system;
  - one warning in 80 repeats of the app's two tests on closing (`is_gone` and
    `complaint`), on the Mac. Its text wasn't kept, and it didn't come back.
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
    rhysd/actionlint .github/workflows/<file>`;
  - clone with `git clone --no-hardlinks` to run studies from a copy on the same
    disk. A plain local clone shares git's files through hard links, which
    Docker can't open: `forge run` made the packings, then stopped;
  - when the hook refuses a commit, the commands after it still run unless they
    are chained to it. #81 was opened without its last commit that way;
  - `gh pr checks --watch` gives up when the connection drops, with checks still
    pending. Look at the checks themselves before believing that it ended;
  - **`gh pr merge` and the green button don't wait for the app's tests.** Tell the lead
    how all the checks ended before they merge;
  - a study that's left to finish without the window keeps a small folder,
    `forge-app-…`, in the system's temporary folder. The system clears it.
- **Leftovers:**
  - on the Mac: the arm64 images, the TeX image under two digests, gitleaks'
    (78 MB) and actionlint's (152 MB);
  - the store holds 368 runs and 341 packings, 72 MB, the benchmark's and the
    regression reference's included. All are stale since #80, and #83 changed the
    simulation's code once more. 18 of the runs are
    from the pilot's first attempt, before decision 0016;
  - branches: `main`, `m2/handoff` and the parked `m1/studies-spec`. The merged ones
    are deleted;
  - the M1 status report, `~/code/drafts/forge-yade-state-of-M1-latest.md`, is
    from 2026-12-23, so it's out of date.
- **Still true from before:**
  - run `git config core.hooksPath tools/hooks` on each new clone;
  - only `-j1` runs repeat bit for bit;
  - YADE logs carry a random cookie, so logs stay out of output checksums;
  - use `iterPeriod`, not `realPeriod`;
  - a NaN in CPM's contact law aborts YADE; the launcher records it as
    `non-finite`;
  - a results write interrupted mid-way leaves a hidden folder in
    `results/<study>/` until cleaned (DATA-4);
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

Proposed, not copied yet. The nineteen before them are all copied. The last six are
from 2026-12-28.

1. YADE's `O.save` leaves out part of CPM's contact state, so a resumed run is
   wrong without any warning. Before relying on a simulator's checkpoints,
   compare a resumed run with an uninterrupted one (decision 0022).
2. macOS's low power mode, on when on battery, goes with simulations a third
   slower. Check `pmset -g` before timing anything.
3. Before a long run over a range of sizes, try the extremes for a minute. A
   sphere packing recipe that settles with 1,000 spheres can fail with 5,000
   (`catalog/packings/cube-50mm.toml`).
4. Before speeding up a slow test suite, time its parts: here one test took over
   half. Then split by file, not by test, when a file's tests share an expensive
   setup: 38 s instead of 71, and 123 unsplit (`cli.simulation_tests`).
5. A check that every requirement is cited by a test doesn't show that the tests
   cover it. Have someone independent compare them with the verification plan.
6. Give every trial that opens a window a hard time limit, such as Python's
   `faulthandler.dump_traceback_later(70, exit=True)`. One without it kept the
   processor busy for an hour.
7. Look at the picture before believing a graphics benchmark: a blank window
   scored 1,800 pictures a second, against a true 277.
8. To put VTK in a PySide6 window, use `vtkGenericOpenGLRenderWindow` inside a
   `QOpenGLWidget`, and call its `SetIsCurrent(True)`, or it draws nothing. The
   widget that VTK ships repaints without end on macOS. A working example is in
   the VTK trial's folder.
9. A stiffness measured from the platens includes how they settle onto the
   specimen, and that doesn't scale with the material. Calibrate on the strain
   inside.
10. An image built again from the same files gets another digest. So build an
    image that derives from a pinned one on that pin, not on a rebuild of it
    (`env/README.md`).
11. Before quoting what a file will cost, write one with everything in it. An
    estimate of 80 kB a snapshot had left out a third of the content, and a
    decision was made on it (decision 0033).
12. A frozen dataclass that holds functions stops being equal to its own copy
    once they're made anew. Leave them out: `field(compare=False)`.
13. VTK's files for points and lines take about 60 lines of NumPy and `zlib` to
    write, exact and the same each time, without VTK (`sim/snapshots.py`). To
    test them in a program that has loaded VTK already, use that same VTK.
14. VTK's sphere mapper crashes on radii in 64 bits, without a message. Give it
    32 (`app/forge_app/specimen.py`).
15. VTK's FXAA filter gives a black picture with Mesa, though it's fine on a Mac.
    To find such things, run the window's tests in a Linux container under
    `xvfb-run`, started with `--init`, or it hangs.
16. VTK crashes if OpenGL is older than it needs. Compare Qt's
    `context().format().version()` before starting VTK. On a Windows machine
    without a graphics chip, Qt's `opengl32sw.dll` can draw instead, but says
    that it has 3.0 only: `.github/workflows/app.yml` has what it takes.
17. VTK deletes what it holds on the graphics chip whenever Python frees it, by
    number, in the context that is current by then. Another window's drawing has
    the same numbers, and goes blank. So VTK has to let go as Qt's context goes
    (`_let_go` in `app/forge_app/specimen.py`). That can't be a method of the
    widget: Qt calls none while it destroys it, and says nothing.
18. As a PySide6 program ends, Python frees what it owns in an order of its own,
    so a clean-up can find what it needs gone. Make such things when they're
    needed, and test the end of the program in a program of its own.
19. See a new test fail on the faulty code before trusting it, more than once if
    the fault comes and goes. The app's closing test passed twice on code that
    was wrong, until it held on to the same things as the case that failed.
20. Tests that pass on the author's computer can lean on it without saying so: on its
    number of cores, for one. GitHub's Mac has three. And `mypy --platform win32`
    finds what Windows lacks from any computer.
21. A program that must outlive the one that starts it needs a session of its own, and
    files to print into: a pipe breaks with its reader. Don't send a signal to a program
    in a container before it has said something, or the signal can be lost
    (`docs/interfaces/commands.md`, `app/forge_app/commands.py`).
22. Python keeps what's written to a file until it has 8 kB. If someone follows the file
    meanwhile, flush each row (decision 0035).
23. In a `QFormLayout` on a Mac, labels that wrap get cut off. Use a `QVBoxLayout` and
    `adjustSize()`, and test each label's height against `heightForWidth`
    (`test_the_dialog_shows_all_that_it_says`).
24. pytest-qt closes a test's windows before the fixtures' own cleanup. What has to
    happen first belongs in `addWidget`'s `before_close_func`.
25. Put faults into new code on purpose and see which the tests catch. It takes 20 s for
    17 if each runs only the tests that should notice, several at a time, with a time
    limit. It found two holes that reading the tests hadn't.
