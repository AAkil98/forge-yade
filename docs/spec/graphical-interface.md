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
  keywords (MUST, SHOULD, MAY) are used as it uses them.
- This document's own requirements are numbered `APP-1`, `APP-2` and so on.
  Every other ID is the project spec's.
- A section number alone (§1.2) is this document's.
- Each section ends with its open questions, if it has any.

## 1. Purpose & the user's path

### 1.1 Purpose

A DEM model is only as good as its micro-parameters, and those can't be
measured. People find them by trial and error: guess, simulate, compare, guess
again. The guesses are rarely written down, so nobody else can check them.

The app does this work with them. They bring what their lab measured. They get
back a calibrated material, how well it fits, and a record that lets anyone
repeat it.

### 1.2 Who it's for

- **First: people who already use DEM,** in research or in industry, and have
  lab numbers for a material. They know what a contact model is, and can judge
  a calibration. They don't know forge-yade, and needn't learn its commands or
  its config files.
- **Then: anyone.** The app is open to everybody, and whoever uses it decides
  what to do with a material (APP-5). Someone who doesn't know DEM has only the
  app's marks to go on, so the marks have to be plain (APP-3, APP-4).

### 1.3 The path, from start to finish

| Step | The user | The app |
|---|---|---|
| 1. Describe | enters the lab's numbers, how they were measured, and where they come from | checks them, and says what's missing or can't be used |
| 2. Propose | reads the proposal, and sets the tolerances | shows the proposed micro-parameters, how sure they are, and the strength and stiffness to expect |
| 3. Confirm | starts the simulations, and watches | runs the proposed values on new packings, and shows each specimen being loaded, with its curve beside the lab's numbers |
| 4. Decide | accepts the material, rejects it, or takes it as it is | shows how far each target was missed or met. "Accepted" is kept for a material that met them all (CAL-4) |
| 5. Export | takes the results away | writes the material with its marks, and a report with the fit, its limits and the record behind it |
| 6. Publish, if they want to | writes a paper's text, in their own editor | puts in the study's figures and values, builds the PDF, and checks that every number can be traced (`forge paper`) |

- **It starts with two numbers:** strength in compression and stiffness, at one
  density. The studies spec decides which others follow.
- **How the proposal is made,** and whether its model comes already trained, is
  for the machine learning spec to settle.
- **A failure is an answer.** If no values match the lab's numbers, the app says
  so, shows the closest it came, and still writes the report.
- **Rejecting loses nothing.** The runs are kept, and the user can start again
  with other numbers or tolerances. The report says that they did.

### 1.4 What it promises

- **APP-1:** The app MUST have no logic of its own (NG2). Everything it does is
  a config file it writes or a `forge` command it runs, and it MUST show both.
  Running the same files from the command line MUST give the same runs, by ID.
- **APP-2:** The app and its simulations run on the user's own machine. The app
  MUST NOT send lab data, or anything made from it, anywhere else. It MAY use
  the network only to download forge's images and its own updates.
- **APP-3:** The app MUST mark every material as proposed, confirmed by
  simulations, or short of its targets, on screen and in every file it exports.
  A proposed value MUST NOT appear without how sure it is.
- **APP-4:** Wherever the app shows or exports a material, it MUST give the
  conditions it was calibrated for, and say that it hasn't been validated when
  that's so (CAL-9).
- **APP-5:** The user decides what to do with a material. The app MUST NOT
  refuse to export one, or to simulate with it, because it missed its targets
  or wasn't validated. It marks it instead (APP-3, APP-4).
- **APP-6:** A user's files (lab data, materials, studies and papers) MUST live
  in a project folder of their own. The app MUST NOT need them to open, change
  or know about forge-yade's repo, or to use git.
- **APP-7:** The app is built and tested on the Mac first. Its public release
  MUST run on macOS, Linux and Windows, so its design MUST NOT depend on
  anything that only one of them has.

**Success:** someone who knows DEM but has never seen forge-yade installs the
app on their own machine, and calibrates a material from their own numbers the
same day, using only the documentation.

- The day includes the downloads and the simulations.
- It's shown with at least one person who had no part in building forge-yade.
- If CPM can't match their material, the app is right to say so, but the test
  hasn't passed. It takes another dataset.

### 1.5 What it leaves out

- **Predicting other densities or pore structures.** The model doesn't get the
  effect of density right yet: that question belongs to the studies spec.
- **Design briefs** (G6's second part), which need those predictions.
- **A service:** no accounts, no server, nothing hosted by us.
- **Clusters.** The app uses the machine it runs on.
- **Other tests and contact models.** It offers what forge has: CPM, and
  compression of a cube.
- **Editing text.** The app builds and checks papers, but the authors write
  them, in the editor they like (NG5).
- **Publishing archives.** `forge release` sends data to Zenodo, which APP-2
  rules out. It stays on the command line.

### 1.6 Open questions

The project lead answered this section's first questions on 2026-12-25. APP-5 to
APP-7 and step 6 record the answers. They raise these, for later sections:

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

## 2. Screens

### 2.1 The screens, and which step each serves

A user's project holds **calibrations** and **papers**. Each calibration goes
through steps 1 to 5 of §1.3 and ends in one material.

| Screen | Step | What it's for |
|---|---|---|
| Set up | before the first use | gets the computer ready |
| Projects | before step 1 | opens a project folder, or makes one |
| Describe | 1 | the lab's numbers |
| Propose | 2 | the proposed values, and the tolerances |
| Confirm | 3 | the simulations, live |
| Result | 4 and 5 | the verdict, the decision and the export |
| Paper | 6 | building and checking a paper |

Inside a project, one window holds everything:

```text
┌───────────────────────────────────────────────────────────────────────┐
│ my-project          Describe ─ Propose ─ [Confirm] ─ Result           │
├──────────────┬──────────────────────────────┬─────────────────────────┤
│ CALIBRATIONS │                              │  stress                 │
│  AAC 500     │                              │    │- - - - lab strength │
│   Proposed   │      the specimen, being     │    │      ╱╲            │
│  Mix B       │      loaded; broken bonds    │    │    ╱   ╲           │
│   Accepted   │      in colour               │    │  ╱                 │
│              │                              │    │╱                   │
│ PAPERS       │                              │    └──────────── strain │
│  Paper 1     ├──────────────────────────────┴─────────────────────────┤
│              │ Specimen 1 done · 2 done · 3 loading · 4 to 10 waiting │
├──────────────┴────────────────────────────────────────────────────────┤
│ 2 of 10 done · about 20 min left           [Stop]   [Show commands]   │
└───────────────────────────────────────────────────────────────────────┘
```

- **On the left,** the project's calibrations and papers, each with its mark.
- **On top,** the steps. Earlier ones can always be looked at again. Changing
  one after simulations have started makes a new calibration, and keeps the old.
- **At the bottom,** what's running, and **Show commands**: the config files
  that the app wrote and the `forge` commands that it ran, ready to copy
  (APP-1).

### 2.2 Each screen

**Set up.** Checks for the container runtime, disk space and forge's images, and
offers to get what's missing, with the size of each download. It ends with a
short test simulation, which also measures how fast this computer is.

**Projects.** Recent projects, *New project*, and *Try an example*. The example
is AAC of 506 kg/m³, from the published values in the studies spec, with its
sources shown. A newcomer can go through every step before typing a number.

**Describe.** The user enters:

- the material's name, its density, compressive strength and stiffness, each
  with its scatter and number of specimens if known;
- how they were measured: the specimens' shape and size, the test standard, and
  anything else worth noting, such as moisture or the loading direction;
- where they come from, and what may be published from them (DATA-9, DATA-12).
  Until the user says otherwise, nothing may be.

Units are the lab's own (MPa, GPa, kg/m³, mm), and the config files hold SI
units (EXP-2). A number that looks like a slip, such as a strength in the wrong
unit, is questioned, not refused.

**Propose.** Three things, one above the other:

- the proposed micro-parameters with their likely range, and the ones held
  fixed, with the source of each;
- the strength and stiffness they should give, beside the lab's numbers. If the
  lab's numbers lie outside what the proposal can be trusted for, that is said
  first;
- the tolerance on each target and the number of specimens to simulate, with the
  time it should take on this computer.

The tolerances are fixed once the simulations start, so nobody can move them to
fit the answer. Changing them afterwards makes a new calibration (§2.1).

**Confirm.** The window drawn above. The user picks which specimen to watch. The
others go on. *Stop* keeps every finished specimen, and starting again makes
only the missing ones (EXP-12).

**Result.** The verdict in one sentence, such as "Strength is within its
tolerance; stiffness is 6% too high, and 5% was allowed." Below it:

- a table: for each target, the lab's value, the simulated mean and scatter, the
  difference, the tolerance, and whether it was met;
- every specimen's curve, with the lab's numbers;
- what the material holds for: its density, packing and test (APP-4).

The choices are *Accept*, *Reject*, *Export* and *Start again from here*.
*Accept* is there only when every target was met. *Export* always is (APP-5).

**Paper.** The user starts a paper from a template, and picks the results it
cites. *Open the text* starts their own editor. *Build* shows the PDF, and
*Check* lists what `forge paper check` found, each with where it is.

### 2.3 The marks

| Mark | Meaning |
|---|---|
| Proposed | comes from the machine learning model. No simulation has checked it |
| Confirmed | simulated, and every target was met |
| Short of its targets | simulated, and at least one target was missed. Says which, and by how much |
| Accepted | confirmed, and the user has accepted it |
| Rejected | the user turned it down. It's kept, with its simulations |

Two more can appear beside any of them: **Not validated**, until a validation
study says otherwise (CAL-9), and **Outside the trained range**, when the lab's
numbers lie where the proposal can't be trusted.

### 2.4 Rules for every screen

- **APP-8:** A mark MUST be readable as words, never as a colour or a symbol
  alone.
- **APP-9:** Closing the app, or a crash, MUST NOT lose anything the user
  entered or any finished simulation. What the app shows when it opens MUST come
  from the project's files, not from a memory of its own.
- **APP-10:** When something fails, the app MUST say what happened, what that
  means for the user's work, and what they can do next. The full log is one
  click away.
- **APP-11:** Before it starts anything that takes over a minute, the app MUST
  say how long it should take. While it runs, it MUST show what's done and
  what's left, and MUST NOT show a percentage that it can't know. A simulation
  stops some way past the peak, so nobody knows beforehand when that will be.
- **APP-12:** Every action MUST be reachable from the keyboard, and every screen
  MUST fit a laptop's display of 1280 × 800.

### 2.5 What forge must be able to do first

Checked in the code on 2026-12-25. §4 decides how.

| The screens need | forge today |
|---|---|
| the curve while a specimen is loaded | nearly: a run writes its curve in blocks, about 15 times in a run of two to three minutes, so it would move in jumps |
| the specimen moving and breaking | **missing:** nothing is recorded of the spheres or their bonds. The run-directory contract has a place for it, `snapshots/` |
| the state of each simulation | there: `forge plan --json`, and the run directories |
| metrics and statistics | there: CSV files, in the data store |
| proposing values, and calibrating | **missing:** planned as `forge calibrate` (CAL-5) |
| a report | **missing,** and not planned anywhere |
| papers | there: `forge paper build` and `forge paper check` |

**Recording snapshots has a cost.** It changes the simulation code, so every
stored run becomes stale (EXP-7), M1's among them. The demo paper's ten runs
would have to be made again, and its figure rebuilt.

### 2.6 Open questions

1. **Is the moving specimen in the first version?** I suggest yes. It's what DEM
   shows and a curve doesn't, and the cost above is paid once, best before
   more studies are run.
2. **What happens to running simulations when the app is closed?** I suggest
   asking the user: stop them, or let them finish.
3. **Can the app run other studies,** such as a sweep or another test on an
   accepted material? I suggest not in the first version. The files it writes
   can be used from the command line meanwhile.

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
| Section 12, RISK-6 | the app and calibration move to M2. Today nothing is built for G6 before M4 | §1.1 |
| NG2 | names this document. The app also reads results, to show them | §1.4 |
| Section 1.4 | a new stakeholder: DEM users from outside the project | §1.2 |
| Section 1.6, question 2 | answered: on their own machines | APP-2 |
| Section 1.6, question 3 | answered: the user, whoever they are | APP-5 |
| G6, and point 3 of 0023 | say that forge gives no answer outside the validated range. APP-5 marks instead of refusing. To settle when design briefs come | APP-5 |
| Glossary | gains *app*, *project folder* and *mark* | the introduction, APP-6, §2.3 |
| ENV-6, sections 5.1 to 5.5 | the app is a new component on the host, where only the `forge` script runs today, and a new interface | APP-1 |
| CAL-4, DATA-9, REPRO-9 | hold for a user's project folder too, not only for the repo | APP-6 |
| ENV-9, REPRO-7 | containers see only the repo and the data store today, and runs record the repo's commit. Both need the project folder and the app's copy of forge | APP-6 |
| Section 4.2 | Windows goes from "best effort, untested" to supported | APP-7 |
| Run-directory contract, simulation code | runs record snapshots of the spheres and their bonds. M1's stored runs become stale | §2.5 |
| Section 8 | `forge calibrate` proposes values from a trained model, and a report is written for each calibration | §2.5 |
