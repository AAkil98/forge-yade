# Graphical interface — Specification

- **Status:** draft. Sections 1 and 2 of 6 are written, and 6 is started.
  Nothing is built from this document until the project spec allows it: decision
  0023 lets it be written early, but not built
- **Companions:** the project specification, `docs/spec/project.md`, called "the
  project spec" here; the machine learning specification (not started); and the
  studies specification for cellular concrete (parked draft)

This document specifies forge-yade's graphical interface: a desktop app, called
"the app" here, since "interface" already means a contract between components.

## Conventions

- Terms have the meanings of the project spec's glossary (CONCEPT-1), and
  keywords (MUST, SHOULD, MAY) are used as it uses them. For readability, "test"
  stands for its *test protocol*, and "simulation" for its *run*.
- This document's own requirements are numbered `APP-1`, `APP-2` and so on.
  Every other ID is the project spec's.
- A section number alone (§1.2) is this document's.
- Each section ends with its open questions, if it has any.

## 1. Purpose & the user's path

### 1.1 Purpose

DEM studies are easy to start and hard to keep in order. Materials, test
settings, scripts, simulations and figures pile up in folders. Months later,
nobody can say which simulation gave which number.

The app keeps that work in order. The user brings materials and chooses tests.
The app runs the studies, ties every result to what produced it, and turns the
results into figures and papers.

**It's a platform, not a tool for one material.** No material and no kind of
test is built into it. Cellular concrete and compression are only the first.

### 1.2 Who it's for

- **First: people who already use DEM,** in research or in industry. They have
  materials of their own, and often scripts. They don't know forge-yade, and
  needn't learn its commands or its config files.
- **Then: anyone.** The app is open to everybody, and whoever uses it decides
  what to do with a material (APP-5). Someone who doesn't know DEM has only the
  app's marks to go on, so the marks have to be plain (APP-3, APP-4).

### 1.3 What a project holds

| Item | What it is | Where it comes from |
|---|---|---|
| Material | values for one contact model's parameters, with their sources | typed in, imported from a file, or found by a calibration |
| Test | a kind of test, with its settings | chosen from the tests that forge has. Later, also the user's own script |
| Lab data | measured values, how they were measured, and what may be published | typed in, or imported. Optional |
| Study | materials, a test, what to vary, and how many specimens | made in the app |
| Paper | a manuscript that cites studies | started from a template |

### 1.4 The path, from start to finish

| Step | The user | The app |
|---|---|---|
| 1. Bring | picks a material or imports one, and adds lab data if they have it | checks it, and says what's missing or can't be used |
| 2. Choose | picks a test, its settings, what to vary and how many specimens | shows every setting with its unit and meaning, and how many simulations it makes |
| 3. Run | starts the simulations, and watches | shows each specimen being loaded, with its curve |
| 4. Read | compares the variations with each other, and with the lab | shows curves, means and scatter, beside the lab's numbers |
| 5. Keep | exports the results, or uses them in another study | writes the files with their marks, and a report with the record behind them |
| 6. Publish, if they want to | writes a paper's text, in their own editor | puts in the figures and values, builds the PDF, and checks that every number can be traced (`forge paper`) |

- **Calibration is a study like any other,** whose aim is to match lab data. By
  hand, the user varies a material's values, and compares the results with the
  lab's numbers.
- **Machine learning is offered once there's enough to learn from.** When a
  project holds enough simulations, with varied enough values, the app offers to
  learn from them and to propose values that match the lab data (APP-10).
- **A failure is an answer.** If nothing matches the lab's numbers, the app says
  so, and shows the closest it came.
- **Nothing is lost.** Every simulation is kept. A user can always go back,
  change something and run again, and the earlier study stays.

### 1.5 What it promises

- **APP-1:** The app MUST have no logic of its own (NG2). Everything it does is
  a config file it writes or a `forge` command it runs, and it MUST show both.
  Running the same files from the command line MUST give the same runs, by ID.
- **APP-2:** The app and its simulations run on the user's own machine. The app
  MUST NOT send lab data, or anything made from it, anywhere else. It MAY use
  the network only to download forge's images and its own updates.
- **APP-3:** The app MUST mark every material with where its values come from
  and what has checked them (§2.3), on screen and in every file it exports. A
  value proposed by machine learning MUST NOT appear without how sure it is.
- **APP-4:** Wherever the app shows or exports a calibrated material, it MUST
  give the conditions it was calibrated for, and say that it hasn't been
  validated when that's so (CAL-9).
- **APP-5:** The user decides what to do with a material. The app MUST NOT
  refuse to export one, or to simulate with it, because it missed its targets
  or wasn't validated. It marks it instead (APP-3, APP-4).
- **APP-6:** A user's files (materials, tests, lab data, studies and papers)
  MUST live in a project folder of their own. The app MUST NOT need them to
  open, change or know about forge-yade's repo, or to use git.
- **APP-7:** The app is built and tested on the Mac first. Its public release
  MUST run on macOS, Linux and Windows, so its design MUST NOT depend on
  anything that only one of them has.
- **APP-8:** The app MUST NOT name any material, contact model, kind of test or
  measurement in its own code. It asks forge which ones exist, with their
  settings, units and limits, and builds its screens from the answer. One that's
  added to forge MUST appear in the app without a change to the app.
- **APP-9:** A kind of test is a plugin: it says which settings it has, what it
  measures, and how YADE carries it out. forge's own tests MUST be plugins too,
  under the same contract that a user's will follow (§4). The first version has
  two, compression and bending, because a contract that has served only one test
  is unproven.
- **APP-10:** Machine learning MUST be optional. It learns only from the
  project's own simulations, and lab data is only the target. The app MUST show
  how well it predicts simulations it hasn't learned from, before the user
  relies on it. Whether that's good enough is the user's decision.

**Success:** someone who knows DEM but has never seen forge-yade installs the
app on their own machine, runs a material of their own through a test, and gets
its curves, scatter and report, the same day, using only the documentation.

- The day includes the downloads and the simulations.
- It's shown with at least one person who had no part in building forge-yade.
- Their material has to suit CPM, the only contact model so far.
- Calibration with machine learning has its own test, in the machine learning
  spec.

### 1.6 What it leaves out

From the first version, but the design allows for them:

- **The user's own YADE scripts.** They come next, once the plugin contract has
  served forge's two tests (APP-9). They'd let people keep what they have, and
  gain repeats, traceability and figures.
- **Other contact models.** CPM only, so "any material" means any that CPM can
  represent. Another joins when a material needs it (ARCH-4).
- **Learning from lab results directly,** such as a producer's hundreds of
  tested mixes. That's another feature, for later.
- **Design briefs** (G6's second part). They need predictions at other
  densities, which the model doesn't get right yet. That belongs to the studies
  spec.
- **Clusters.** The app uses the machine it runs on.

For good:

- **A service:** no accounts, no server, nothing hosted by us.
- **Editing text.** The app builds and checks papers, but the authors write
  them, in the editor they like (NG5).
- **Publishing archives.** `forge release` sends data to Zenodo, which APP-2
  rules out. It stays on the command line.

### 1.7 Open questions

For later sections:

1. **How does a project folder keep its history?** Three rules assume that a
   user's files are committed to forge-yade's repo: figures are built only from
   committed files (REPRO-9), accepting a material is a commit (CAL-4), and
   importing lab data takes a script in the repo (DATA-9). I suggest that the
   app keeps a git history inside the project folder, which the user never has
   to see. For §4.
2. **How does forge reach a user who never sees its repo?** Today it runs from a
   checkout. I suggest that each version of the app carries a fixed copy of
   forge, and records which one. For §3.
3. **How does forge run on Windows?** Its host script is a POSIX shell script,
   and Docker via WSL2 is untested. For §3, before a technology is chosen.
4. **Does the report need LaTeX?** Building papers takes an image that adds
   2.8 GB to the download. I suggest a report that doesn't need it, so that
   only those who build a paper download it. For §3.
5. **What must a user's own script look like?** A usual YADE script builds its
   specimen and its material as well as the test, so it isn't only a test. I
   suggest allowing both: a whole script that says which settings it takes and
   what it measures, and a test that receives a specimen from forge. forge can't
   vouch for either, and says so (§2.3). For §4.

## 2. Screens

### 2.1 The screens, and which steps each serves

| Screen | Step | What it's for |
|---|---|---|
| Set up | before the first use | gets the computer ready |
| Projects | before step 1 | opens a project folder, or makes one |
| Material, Test, Lab data | 1 and 2 | one screen for each kind of item: look at it, change it, import or export it |
| Study | 2 to 5 | three parts: Plan, Run and Results |
| Calibrate | 4 and 5, optional | matches a material to lab data, with machine learning once there's enough to learn from |
| Paper | 6 | building and checking a paper |

Inside a project, one window holds everything. Here a study is running:

```text
┌───────────────────────────────────────────────────────────────────────┐
│ my-project › Mix B in compression          Plan ─ [Run] ─ Results     │
├──────────────┬──────────────────────────────┬─────────────────────────┤
│ MATERIALS    │                              │  stress                 │
│  AAC 500     │                              │    │                    │
│  Mix B       │                              │    │      ╱╲            │
│ TESTS        │      the specimen, being     │    │    ╱   ╲           │
│  Compression │      loaded; broken bonds    │    │  ╱                 │
│  Bending     │      in colour               │    │╱                   │
│ LAB DATA     │                              │    └──────────── strain │
│ STUDIES      │                              │                         │
│  Mix B, comp.├──────────────────────────────┴─────────────────────────┤
│ PAPERS       │ Specimen 1 done · 2 done · 3 loading · 4 to 10 waiting │
├──────────────┴────────────────────────────────────────────────────────┤
│ 2 of 10 done · about 20 min left           [Stop]   [Show commands]   │
└───────────────────────────────────────────────────────────────────────┘
```

- **On the left,** everything the project holds, each material with its mark.
- **In the middle,** the item that's open. The picture and the axes come from
  the test: another test shows other ones (APP-8).
- **At the bottom,** what's running, and **Show commands**: the config files
  that the app wrote and the `forge` commands that it ran, ready to copy
  (APP-1).

### 2.2 Each screen

**Set up.** Checks for the container runtime, disk space and forge's images, and
offers to get what's missing, with the size of each download. It ends with a
short test simulation, which also measures how fast this computer is.

**Projects.** Recent projects, *New project*, and *Try an example*. The example
holds AAC of 506 kg/m³, with published lab data and its sources, studies that
have already run, and enough varied simulations to try machine learning on. A
newcomer can see everything work before bringing anything.

**Material.** The contact model, then each of its parameters with its value,
unit, meaning and source. *New*, *Copy* and *Import* make one, and *Export*
writes one to a file that another project can import.

**Test.** What the test does, what it measures, and its settings, each with its
unit and meaning. A setting that the user leaves alone keeps the value the test
comes with, and that value is shown (ARCH-3). Settings can be saved under a
name and used again.

**Lab data.** The user enters:

- the measured values, each with its scatter and number of specimens if known;
- how they were measured: the specimens' shape and size, the test standard, and
  anything else worth noting, such as moisture or the loading direction;
- where they come from, and what may be published from them (DATA-9, DATA-12).
  Until the user says otherwise, nothing may be.

Units are the lab's own, such as MPa and mm, and the config files hold SI units
(EXP-2). A number that looks like a slip, such as a strength in the wrong unit,
is questioned, not refused.

**Study: Plan.** The user picks:

- one material or several, and a test;
- the specimen: its shape and size, and the size of its spheres;
- what to vary: any setting of the material, the specimen or the test, with the
  values to try;
- how many specimens to make of each;
- lab data to compare with, if they have it.

The app shows the number of simulations this makes, and the time and disk space
they should take on this computer.

**Study: Run.** The window drawn above: the specimen moves and breaks as it's
loaded, and its curve grows beside it. The user picks which specimen to watch.
The others go on. *Stop* keeps every finished specimen, and starting again makes
only the missing ones (EXP-12).

**Study: Results.** Every specimen's curve, then each variation's mean and
scatter, beside the lab's numbers if there are any. *Export* writes the data,
the figures and the report. *Use in a paper* and *Calibrate from this* go on to
the next screens.

**Calibrate.** The user picks lab data as the target, sets a tolerance on each
number, and chooses which of the material's values may change. Then:

1. **Closest so far.** The app lists the variations already simulated that come
   closest to the lab's numbers.
2. **Is there enough to learn from?** If there isn't, the app says what's
   missing, for example "all 40 simulations use the same stiffness", and offers
   to plan the study that would fill the gap. If there is, *Learn* trains the
   model and shows how well it predicts simulations that were set aside.
3. **Proposal.** The proposed values, how sure they are, and what they should
   give, beside the lab's numbers.
4. **Confirm.** The app plans a study with those values, on new packings. Its
   verdict is one sentence, such as "Strength is within its tolerance;
   stiffness is 6% too high, and 5% was allowed."

The choices are then *Accept*, *Reject* and *Export*. *Accept* is there only
when every target was met. *Export* always is (APP-5). The tolerances are fixed
once the confirming study starts, so nobody can move them to fit the answer.
Changing them afterwards starts a new calibration, and keeps the old one.

**Paper.** The user starts a paper from a template, and picks the results it
cites. *Open the text* starts their own editor. *Build* shows the PDF, and
*Check* lists what `forge paper check` found, each with where it is.

### 2.3 The marks

A material has one of these:

| Mark | Meaning |
|---|---|
| Given | typed in or imported, with its source. Nothing was checked here |
| Proposed | comes from machine learning. No simulation has checked it |
| Confirmed | simulated, and every target was met |
| Short of its targets | simulated, and at least one target was missed. Says which, and by how much |
| Accepted | confirmed, and the user has accepted it |
| Rejected | the user turned it down. It's kept, with its simulations |

Three more can appear beside a material or a result:

- **Not validated:** no validation study has checked it (CAL-9);
- **Outside what was learned:** the lab's numbers lie where the project's
  simulations say little;
- **The user's own test:** forge ran a script that isn't one of its own, and
  can't vouch for what it measures. For when users can bring scripts (§1.6).

### 2.4 Rules for every screen

- **APP-11:** A mark MUST be readable as words, never as a colour or a symbol
  alone.
- **APP-12:** Closing the app, or a crash, MUST NOT lose anything the user
  entered or any finished simulation. If simulations are running when the user
  closes the app, it MUST ask whether to stop them or let them finish. What it
  shows when it opens MUST come from the project's files, not from a memory of
  its own.
- **APP-13:** When something fails, the app MUST say what happened, what that
  means for the user's work, and what they can do next. The full log is one
  click away.
- **APP-14:** Before it starts anything that takes over a minute, the app MUST
  say how long it should take. While it runs, it MUST show what's done and
  what's left, and MUST NOT show a percentage that it can't know. A compression
  test stops some way past the peak, for example, so nobody knows beforehand
  when that will be.
- **APP-15:** Every action MUST be reachable from the keyboard, and every screen
  MUST fit a laptop's display of 1280 × 800.

### 2.5 What forge must be able to do first

Checked in the code on 2026-12-25. §4 decides how.

| The screens need | forge today |
|---|---|
| any material that suits CPM | there: a file, no code. Never tried with a second one |
| a second kind of test | **missing:** compression is written into six files besides its own. Each new test would need the same six edits |
| the list of materials, tests, settings, units and measurements | partly: the schemas hold them, but no command gives them out |
| projects outside forge-yade's repo | **missing:** studies and the catalog are read from the repo |
| the curve while a specimen is loaded | nearly: a run writes its curve in blocks, about 15 times in a run of two to three minutes, so it would move in jumps |
| the specimen moving and breaking | **missing:** nothing is recorded of the spheres or their bonds. The run-directory contract has a place for it, `snapshots/` |
| the state of each simulation | there: `forge plan --json`, and the run directories |
| metrics and statistics | there: CSV files, in the data store |
| a report | **missing,** and not planned anywhere |
| learning, and proposing values | **missing:** `forge calibrate` is planned (CAL-5), but works in rounds of its own, not from a project's simulations |
| papers | there: `forge paper build` and `forge paper check` |

**Test plugins and snapshots both change the simulation code,** so every stored
run becomes stale (EXP-7). The runs are kept, and what they showed still stands.
But the demo paper's ten have to be made again, and its figure rebuilt. Making
both changes together means paying that once.

### 2.6 Open questions

1. **Is Calibrate in the first version?** I suggest that it comes second, still
   within M2, together with machine learning. Until then a user can calibrate by
   hand, with a study that varies the values and shows the lab's numbers beside
   the results.

## 3. How it's built and installed

_TBD_

## 4. Its interface with forge

_TBD_

## 5. How it's verified

_TBD_

## 6. Edits the project spec needs

Collected as the sections are written. Together they need a decision record that
replaces point 6 of 0023, and the project lead's approval (ROAD-3).

| Where | What changes | From |
|---|---|---|
| Section 12, RISK-6 | the app, test plugins and machine learning move to M2. Today nothing is built for G6 before M4 | §1.1 |
| G5, CONCEPT-2 | independence from the kind of test joins independence from the material | APP-8, APP-9 |
| ARCH-4, section 5.5 | tests become plugins, with a contract of their own | APP-9 |
| NG2 | names this document. The app also reads results, to show them | §1.5 |
| Section 1.4 | a new stakeholder: DEM users from outside the project | §1.2 |
| Section 1.6, question 2 | answered: on their own machines | APP-2 |
| Section 1.6, question 3 | answered: the user, whoever they are | APP-5 |
| G6, and point 3 of 0023 | say that forge gives no answer outside the validated range. APP-5 marks instead of refusing. To settle when design briefs come | APP-5 |
| Glossary | gains *app*, *project folder*, *plugin* and *mark* | the introduction, APP-6, APP-9, §2.3 |
| ENV-6, sections 5.1 to 5.5 | the app is a new component on the host, where only the `forge` script runs today, and a new interface | APP-1 |
| CAL-4, DATA-9, REPRO-9 | hold for a user's project folder too, not only for the repo | APP-6 |
| ENV-9, REPRO-7 | containers see only the repo and the data store today, and runs record the repo's commit. Both need the project folder and the app's copy of forge | APP-6 |
| Section 4.2 | Windows goes from "best effort, untested" to supported | APP-7 |
| Run-directory contract, simulation code | runs record snapshots of the spheres and their bonds. M1's stored runs become stale | §2.5 |
| Section 8 | calibration can learn from simulations that a project already holds, not only from rounds of its own. A report is written for each study | APP-10, §2.5 |
