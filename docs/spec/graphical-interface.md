# Graphical interface — Specification

- **Status:** agreed, all six sections. Version 1 is being built from it
  (decision 0029). Until the project spec is updated, section 6 says where the
  two differ
- **Companions:** the project specification, `docs/spec/project.md`, called "the
  project spec" here; the prediction specification, for version 2 (not started);
  and the studies specification for cellular concrete (parked draft)

This document specifies forge-yade's graphical interface: a desktop app, called
"the app" here, since "interface" already means a contract between components.

## Conventions

- Terms have the meanings of the project spec's glossary (CONCEPT-1), and
  keywords (MUST, SHOULD, MAY) are used as it uses them. For readability, "test"
  stands for its *test protocol*, "simulation" for its *run*, and "engine" for
  the sealed Linux system with YADE that is its *environment image*.
- This document's own requirements are numbered `APP-1`, `APP-2` and so on.
  Every other ID is the project spec's.
- A section number alone (§1.2) is this document's.
- **Version 1** is the app that M2 delivers, and this document describes it.
  **Version 2** adds *prediction*, machine learning above all (decision 0028).
  Whatever waits for version 2 says so.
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

- **Calibration is a study** whose aim is to match lab data. A material is
  *calibrated* when it matches the lab's numbers, and *trusted* once it also
  predicts one that it wasn't fitted to. §2.5 says how.
- **From version 2, machine learning is offered once there's enough to learn
  from.** When a project holds enough simulations, with varied enough values,
  the app offers to learn from them and to propose values that match the lab
  data (APP-10). Calibration doesn't wait for it.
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
  the network only to download the engine and its own updates.
- **APP-3:** The app MUST mark every material with where its values come from
  and what has checked them (§2.3), on screen and in every file it exports. A
  value proposed by machine learning MUST NOT appear without how sure it is.
- **APP-4:** Wherever the app shows or exports a calibrated material, it MUST
  give the conditions it was calibrated for, and say whether it's trusted
  (§2.5).
- **APP-5:** The user decides what to do with a material. The app MUST NOT
  refuse to export one, or to simulate with it, because it missed its targets or
  isn't trusted. It marks it instead (APP-3, APP-4).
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
- **APP-10:** Machine learning comes with version 2, and MUST be optional. It
  learns only from the project's own simulations, and lab data is only the
  target. The app MUST show how well it predicts simulations it hasn't learned
  from, before the user relies on it. Whether that's good enough is the user's
  decision.

**Success:** someone who knows DEM but has never seen forge-yade installs the
app on their own machine, runs a material of their own through a test,
calibrates it to their lab's strength and stiffness, and gets the curves, the
scatter and a report, the same day, using only the documentation.

- The day includes the downloads and the simulations.
- It's shown with at least one person who had no part in building forge-yade.
- Their material has to suit CPM, the only contact model so far.
- Prediction will have its own test, in its specification.

### 1.6 What it leaves out

From 1.0, but the design allows for them:

- **The user's own YADE scripts.** They come next, in 1.1, once the plugin
  contract has served forge's two tests (APP-9). They'd let people keep what
  they have, and gain repeats, traceability and figures.
- **Other contact models.** CPM only, so "any material" means any that CPM can
  represent. Another joins when a material needs it (ARCH-4).
- **Clusters.** The app uses the machine it runs on.

Until version 2, which adds prediction (decision 0028):

- **Machine learning.** Version 1 calibrates by rule and by hand (§2.5).
- **Learning from lab results directly,** such as a producer's hundreds of
  tested mixes.
- **Design briefs** (G6's second part). They need predictions at other
  densities, which the model doesn't get right yet. That belongs to the studies
  spec.

For good:

- **A service:** no accounts, no server, nothing hosted by us.
- **Editing text.** The app builds and checks papers, but the authors write
  them, in the editor they like (NG5).
- **Publishing archives.** `forge release` sends data to Zenodo, which APP-2
  rules out. It stays on the command line.

## 2. Screens

### 2.1 The screens, and which steps each serves

| Screen | Step | What it's for |
|---|---|---|
| Set up | before the first use | gets the computer ready |
| Projects | before step 1 | opens a project folder, or makes one |
| Material, Test, Lab data | 1 and 2 | one screen for each kind of item: look at it, change it, import or export it |
| Study | 2 to 5 | three parts: Plan, Run and Results |
| Calibrate | 4 and 5, optional | matches a material to lab data, and checks whether it can be trusted |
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

**Set up.** Checks for disk space, for the engine and for what opens it (§3.2),
and offers to get what's missing, with the size of each download. It ends with a
short test simulation, which also measures how fast this computer is.

**Projects.** Recent projects, *New project*, and *Try an example*. The example
holds AAC of 506 kg/m³, with published lab data and its sources, studies that
have already run and, once the app has machine learning, enough varied
simulations to try it on. A newcomer can see everything work before bringing
anything.

**Material.** The contact model, then each of its parameters with its value,
unit, meaning and source. *New*, *Copy* and *Import* make one, and *Export*
writes one to a file that another project can import.

**Test.** What the test does, what it measures, and its settings, each with its
unit and meaning. A setting that the user leaves alone keeps the value the test
comes with, and that value is shown (ARCH-3). Settings can be saved under a
name and used again.

**Lab data.** The user enters:

- the measured values, each with its scatter and number of specimens if known;
- how they were measured: the specimens' shape and size, the test standard,
  where the strain was measured (APP-18), and anything else worth noting, such
  as moisture or the loading direction;
- where they come from, and what may be published from them (DATA-9, DATA-12).
  Until the user says otherwise, nothing may be.

Units are the lab's own, such as MPa and mm, and the config files hold SI units
(EXP-2). A number that looks like a slip, such as a strength in the wrong unit,
is questioned, not refused.

**Study: Plan.** The user picks:

- one material or several, and a test;
- the specimen: its shape and size, and the size of its spheres. If the material
  still has to be calibrated, the app advises settling the sphere size first,
  since a calibration holds for one size only (APP-20);
- what to vary: any setting of the material, the specimen or the test, with the
  values to try;
- how many specimens to make of each;
- lab data to compare with, if they have it.

The app shows the number of simulations this makes, and the time and disk space
they should take on this computer.

**Study: Run.** The window drawn above: the specimen moves and breaks as it's
loaded, and its curve grows beside it. The user picks which specimen to watch,
turns it around, cuts it open, colours it by damage or stress, and clicks a
sphere or a bond to read its values. The others go on. *Stop* keeps every
finished specimen, and starting again makes only the missing ones (EXP-12).

**Study: Results.** Every specimen's curve, then each variation's mean and
scatter, beside the lab's numbers if there are any. A finished specimen can be
watched again, and opened in ParaView. *Export* writes the data, the figures and
the report. *Use in a paper* and *Calibrate from this* go on to the next
screens.

**Calibrate.** The user picks the lab data. For each number, they choose whether
it sets a value or is kept back as a check, and set its tolerance. The app shows
which of the material's values that frees, and the ways to find them (§2.5).
Then:

1. **Start.** The app plans a study of the material as it stands, to see how far
   off it is.
2. **Propose.** The new values, where they come from, how sure they are, and
   what they should give, beside the lab's numbers.
3. **Confirm.** The app plans a study with those values, on new packings. Its
   verdict is one sentence for each number, such as "Strength is met: 0.7% below
   the lab's, and 5% was allowed."
4. **Check.** If a lab number was kept back, the app plans the test that
   predicts it, and gives the same kind of verdict.

From version 2, to propose by machine learning, the app first says whether
there's enough to learn from. If there isn't, it says what's missing, for
example "all 40 simulations use the same stiffness", and offers to plan the
study that would fill the gap. If there is, *Learn* trains the model and shows
how well it predicts simulations that were set aside.

The choices are then *Accept*, *Reject* and *Export*. *Accept* is there only
when every number that set a value was met. *Export* always is (APP-5).

**Paper.** The user starts a paper from a template, and picks the results it
cites. *Open the text* starts their own editor. *Build* shows the PDF, and
*Check* lists what `forge paper check` found, each with where it is.

### 2.3 The marks

A material has one of these:

| Mark | Meaning |
|---|---|
| Given | typed in or imported, with its source. Nothing was checked here |
| Proposed | comes from a rule or, from version 2, machine learning. No simulation has checked it |
| Calibrated | simulated, and every lab number it was fitted to is met |
| Can't tell yet | simulated, but with too few specimens to say. Says how many more would settle it |
| Short of its targets | simulated, and at least one lab number was missed. Says which, and by how much |
| Accepted | calibrated, and the user has accepted it |
| Rejected | the user turned it down. It's kept, with its simulations |

Others can appear beside a material or a result:

- **Trusted,** or **Not trusted yet:** whether it also predicted a lab number
  that was kept back. It's the project spec's *validated* (CAL-9);
- **Not calibrated for this,** or **Not checked for this:** the study differs
  from the calibration (APP-20);
- **More free values than lab numbers:** other values would match as well
  (APP-16);
- **Made with an earlier version:** the simulation code has changed since. The
  result isn't wrong, and it's rerun only if the user asks (APP-23);
- **Outside what was learned,** from version 2: the lab's numbers lie where the
  project's simulations say little;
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

### 2.5 Calibration

Agreed with the project lead on 2026-12-25. forge does the calculating, and the
app shows it (APP-1).

**What the words mean.** A material is **calibrated** when it matches the lab's
numbers within set tolerances. Any model with enough free values can do that. It
is **trusted** only once it also predicts a lab number that it wasn't fitted to,
such as the strength in bending after a calibration in compression.

**Which values change**

- **APP-16:** A calibration frees one value of the material for each lab number
  that sets one, and holds the others fixed, with their sources. A lab number
  either sets a value or checks the result, and MUST NOT do both. The user MAY
  free more, and the app then marks the material (§2.3).

Which values are freed, and in what order, comes with the contact model, not
with the app (APP-8). For CPM:

| Lab numbers that set a value | Values that change |
|---|---|
| stiffness | `young` |
| and strength in compression | `eps_crack_onset`, with `sigma_t` in step |
| and a third, such as strength in bending | `sigma_t` on its own |

The app never frees the reach of the bonds (`interaction_radius`) by itself:
from 1.5 to 1.8 it raised the strength 2.6 times.

**How they're found**

- **APP-17:** The app MUST offer every way that applies, in this order:
  1. **by rule,** when the contact model has one that leads from the simulated
     numbers to the lab's;
  2. **by machine learning,** from version 2, when there's enough to learn from
     (APP-10);
  3. **by hand,** always: the user varies values, and the app lists the
     variations that come closest.

CPM has a rule: `young` scales the stiffness, and `young`, `eps_crack_onset` and
`sigma_t` together scale the strength. In a throwaway trial on 2026-12-25, one
correction took M1's material from 7.15 MPa and 2.81 GPa to 3.91 MPa and
1.54 GPa, over six specimens. The lab's numbers are 3.94 MPa and 1.56 GPa.

**What is compared**

- **APP-18:** The app MUST ask where the lab measured the strain: on the
  specimen or between the platens. forge MUST measure it in the same place, or
  say that it didn't.

This decides whether calibration works. Between the platens, the strain includes
their settling onto the specimen's uneven faces. In the same trial, M1's
material came out at 1.87 GPa from the platens and 2.81 GPa inside. CPM's rule
held within 1% inside, and missed by 17% from the platens.

**When a match is good enough**

- **APP-19:** Each lab number gets one of three verdicts, from the 90% interval
  of the simulated mean, as in REPRO-6. The tolerance is 5% unless the user sets
  another. It's set before the confirming study starts, and so is the number of
  specimens. If either changes afterwards, the report MUST say so.

| Verdict | When |
|---|---|
| Met | the whole interval is within the tolerance |
| Missed | the whole interval is outside it |
| Can't tell yet | the interval crosses the limit |

The first study measures the scatter, so the app can say how many specimens the
confirming one needs. Beside each verdict it shows how sure the lab's own number
is. A match can't be better known than what it was matched to.

**What a calibrated material holds for**

- **APP-20:** When a study uses a calibrated material in other conditions, the
  app MUST mark its results, and MUST NOT refuse to run it (APP-5):

| What differs | Mark | What the app offers |
|---|---|---|
| how the specimen is built: sphere size, packing density, reach of the bonds | Not calibrated for this | to calibrate again |
| the specimen's size or shape, or the loading speed | Not checked for this | a study that checks it |
| the kind of test | Not trusted yet, until it predicts a lab number of that test | to compare with one, if there is one |

Sphere size matters most. With the same values, the strength of a solid cube
went from 4.1 MPa with spheres of 6.25 mm to 8.3 MPa with 2.1 mm, in throwaway
runs on 2026-12-23.

### 2.6 What forge must be able to do first

Checked in the code on 2026-12-25. §4 decides how.

| The screens need | forge today |
|---|---|
| any material that suits CPM | there: a file, no code. Never tried with a second one |
| a second kind of test | **missing:** compression is written into six files besides its own. Each new test would need the same six edits |
| the list of materials, tests, settings, units and measurements | partly: the schemas hold them, but no command gives them out |
| projects outside forge-yade's repo | **missing:** studies and the catalog are read from the repo |
| the curve while a specimen is loaded | nearly: a run writes its curve in blocks, about 15 times in a run of two to three minutes, so it would move in jumps |
| the specimen moving and breaking | **missing,** but YADE can do it: its `VTKRecorder` saves spheres, bonds and, for CPM, each sphere's damage and stress. The run-directory contract has a place for the files, `snapshots/` |
| the strain inside the specimen | **missing:** only the platens' is recorded |
| the state of each simulation | there: `forge plan --json`, and the run directories |
| metrics and statistics | there: CSV files, in the data store |
| calibrating by rule | **missing** |
| the three verdicts | partly: `forge compare` makes the same kind of test, between two sets of results |
| learning, and proposing values | for version 2, and **missing:** `forge calibrate` is planned (CAL-5), but works in rounds of its own, not from a project's simulations |
| a report | **missing,** and not planned anywhere |
| papers | there: `forge paper build` and `forge paper check` |

**Three of these change the simulation code:** test plugins, snapshots and the
strain inside. Each makes every stored run stale (EXP-7). The runs are kept, and
what they showed still stands. But the demo paper's ten have to be made again,
and its figure rebuilt. Releasing the changes together means paying that once.
They're still made one at a time, plugins first (§5.4).

### 2.7 Open questions

1. **How far does CPM's rule hold?** It was tried on one material and one sphere
   size, in compression, on six specimens. Before a release it has to be tried
   with finer spheres and a quite different material. For the studies spec.
2. **What if bending comes out wrong?** The rule moves the strength in
   compression and in tension together, so it can't mend a wrong ratio between
   them. From the strength of the bonds, a rough estimate puts AAC's tension
   about 40% too low. The material would then be calibrated and not trusted.
   Freeing `sigma_t` might mend it, and takes one more lab number to check
   against. For the studies spec.

## 3. How it's built and installed

Agreed with the project lead on 2026-12-25, question by question.

### 3.1 What the user gets

Two things, kept apart because they change at very different speeds:

| Part | What it holds | Size | How often it changes |
|---|---|---|---|
| The app | the window, forge's code, and the materials and tests that come with forge | about 200 MB, estimated | with every version |
| The engine | Linux and YADE, pinned as for any forge run (ENV-1) | about 0.7 GB to download | rarely |

- **APP-21:** The app carries forge's code, and MUST hand it to the engine
  read-only. A user can copy the materials and tests that come with it into a
  project, and change them there.
- **APP-22:** The engine is downloaded once, and MUST be checked against its
  checksum before its first use. It holds the released YADE, unchanged (NG1).
- **APP-23:** Every result MUST record the app's version and the engine it came
  from. An update MUST NOT rerun, change or delete a result by itself. Results
  whose simulation code has changed since are marked (§2.3).

If forge's code were inside the engine, every update would make another engine.
A run's ID depends on its environment (EXP-6), so each update would make all of
a user's simulations look out of date.

### 3.2 How the engine is opened

| System | What opens it | What the user installs |
|---|---|---|
| Windows | WSL, the Linux layer that's part of Windows. The app adds the engine to it from one file | the app |
| Mac | Docker or Podman | the app, and one of them |
| Linux | Docker or Podman | the app, and one of them if it's missing |

Docker Desktop and Podman normally run on WSL on Windows, so going straight to
it asks nothing more of the user, and takes a program out of the middle. WSL may
be switched off: turning it on takes an administrator, and often a restart. *Set
up* says so, and how.

- **APP-24:** The engine MUST be sealed in the same way on every system: no
  network, and nothing of the user's computer in sight except the project
  folder, the data store and forge's code (ENV-9). On Windows no container
  runtime does this, so the app has to, and a test MUST check it.
- **APP-25:** Before the app is released for a system, a study run there MUST
  pass `forge compare` against the reference results (REPRO-6).

**Turned down:**

- **Building YADE for Windows and Mac,** without an engine: smaller, with
  nothing else to install. But nobody seems to have done it, it means changing
  YADE, and the whole project would rest on it.
- **Asking every user for Docker:** Docker Desktop needs a paid licence in
  larger companies.

**Later, perhaps:** on Macs with an Apple chip and a recent macOS, Apple's own
tools can run Linux containers. That would spare those users Docker or Podman.

### 3.3 What it's built with

| Part | Choice | Why |
|---|---|---|
| Window | Python with Qt (PySide6) | forge's own language, so one person can keep up both, and users can contribute |
| Moving specimen | VTK | made for scientific pictures. ParaView is built with it, and with Qt |
| Live curves | pyqtgraph | made for curves that change quickly. Figures for papers still come from forge |
| Forms | generated from forge's schemas | a new test gets its form without a change to the app (APP-8) |
| Tests | pytest, with pytest-qt | the project's tools already |
| Installers | PyInstaller. Fallback: Briefcase | makes a program that needs no Python on the user's computer |

**Fallback for Qt:** Electron with TypeScript, whose look needs less work. It
would add a second language, and has only a part of VTK. What would trigger the
switch: Qt and VTK failing to work together on one of the three systems.

- **VTK draws inside Qt's own graphics widget:** its
  `vtkGenericOpenGLRenderWindow` in a `QOpenGLWidget`. The Qt widget that comes
  with VTK for Python, `QVTKRenderWindowInteractor`, repainted without end on
  the Mac: it kept the processor busy while nothing moved, and the window never
  answered.
- **The code lives in `app/`,** in forge-yade's repo, so that the app and forge
  change together.
- **It's developed outside the containers,** since a window needs the computer's
  own screen. Its packages stay in a virtual environment inside `app/`, and
  nothing is installed for the whole computer.
- **Licences:** the app's own code is MIT, like forge's. Qt's is the LGPL, which
  allows this while Qt stays a separate library. YADE's is the GPL, and it stays
  a separate program, in the engine.

### 3.4 The specimen's files

- **APP-26:** Snapshots of the specimen MUST be files in VTK's own formats,
  which ParaView opens as they are. The app MUST NOT be the only way to look at
  them.

What the app shows is described in §2.2. For anything more, there's ParaView.

### 3.5 Installing, updating and signing

- **Systems supported:** Windows 11, the two latest versions of macOS on Apple
  chips, and Ubuntu's two latest long-term releases.
- **One file for each system:** `.exe` for Windows, `.dmg` for Mac, AppImage for
  Linux. GitHub's machines make all three, and they're published with the
  project's releases, which decision 0028 says how to number.
- **APP-27:** The app MAY say that a new version exists, and MUST NOT install it
  unless the user says so. Every released version stays available, so that an
  old result can be made again as it was.
- **APP-28:** Installing the app itself SHOULD NOT need an administrator.
- **Each Windows installer is tried on an ordinary computer,** WSL included,
  before anyone else gets it. The project lead has one.

**Signing.** Windows and Mac warn users about a program from an unknown
developer. Test versions go out unsigned. Before the public release:

| System | How | Cost |
|---|---|---|
| Windows | the SignPath Foundation, which signs open-source projects and appears as the publisher | free, if they accept the project |
| Mac | Apple's developer membership | about $99 a year |

Applying and paying are the project lead's to do, and to decide.

### 3.6 The report

forge writes each study's report as one web page, with its figures inside. It
opens in any browser, which can also print it to a PDF. So a report never needs
LaTeX, whose 2.8 GB are downloaded only by those who build a paper.

### 3.7 Open questions

1. **Is it fast enough on ordinary computers?** VTK is, on the project lead's
   Mac (§5.4), which has a much faster graphics chip than most laptops. It
   should be tried on the Windows computer too, along with simulations under
   WSL, before much is built.

## 4. Its interface with forge

Agreed with the project lead on 2026-12-25, question by question.

### 4.1 Commands and files, and nothing else

The app runs the `forge` commands that anyone could type, and reads the files
that they write. There's no server and no hidden connection between the two.

- **APP-29:** The app and forge MUST exchange nothing but commands and files.
  The app MUST NOT import forge's code.
- **APP-30:** Every command that the app uses MUST be able to answer in JSON, in
  a form defined in `schemas/` (ARCH-10).

| Command | What the app uses it for | Today |
|---|---|---|
| `forge list` | which materials, tests, contact models and measurements exist, with their settings, units and limits | **missing** |
| `forge check` | the problems in a study's files | there, as text |
| `forge plan` | a study's simulations, the state of each, and how long it should take | there, in JSON too (decision 0037) |
| `forge run` | starting the simulations. It reports each one's start, end or failure, one line for each event | there, in JSON too (decision 0036) |
| `forge results` | metrics, statistics and the report | there, in JSON too (decision 0038), without the report |
| `forge calibrate` | new values by rule, or by learning from version 2, and the verdicts (§2.5) | **missing** |
| `forge paper build`, `forge paper check` | papers | there, as text |

**The live view doesn't come through a command.** The app reads the curve and
the specimen from the files that each simulation writes as it goes. Until
`forge list` exists, it also reads the names and units of what a test measures
from the test's `test.toml` (decision 0034).

- **APP-31:** forge runs as a program of its own. If the app crashes, or the
  user closes it and lets the simulations finish, they MUST go on. When the app
  opens again, it finds their state in the run directories.
- *Stop* sends forge the same signal as Ctrl-C.
- **APP-32:** Unless the user chooses otherwise, the app MUST leave at least two
  of the computer's cores free while simulations run. One simulation can always
  run, even on a computer with two cores.
- **APP-33:** On Windows, the app MUST check when it starts that the engine is
  as it was delivered, and offer to put the original back if it isn't. WSL keeps
  whatever changes. Docker and Podman start from an untouched copy each time.

### 4.2 The project folder

A user's own files and the simulations are kept apart:

| | What it holds | Where | May it be synced? |
|---|---|---|---|
| Project folder | materials, tests, lab data, studies, papers and reports: small files | wherever the user likes | yes |
| Data store | packings, simulations and results: many files, and larger | a folder on the computer's own disk, which the app makes and looks after | no: a sync service can damage it (the data-store contract, section 5) |

```text
my-project/
├── project.toml      # the project's name, and the app's version that last saved it
├── materials/
├── tests/
├── lab-data/
├── studies/
├── papers/
└── reports/
```

All the projects on a computer share one data store, so a simulation that two
studies need is made once (EXP-6).

- **APP-34:** The app MUST NOT keep simulations in the project folder. *Export
  project* packs the folder and its simulations into one file, and *Import*
  opens that file on another computer.
- **APP-35:** When a study starts, forge MUST save a copy of the files that it
  uses with the results: the study, its materials, its test and its lab data.
  The user can look at that copy, and bring it back into the project.

**There's no git.** Every simulation already records everything that went into
it, so changing a material later doesn't touch an old result. forge itself needs
git only to know which code it's running, and in the app that's the app's
version. A hidden git folder could be damaged by a sync service, and on many
Windows computers OneDrive syncs the user's documents.

What this gives up is the history of files that were changed and never run.
Anyone who wants it can put the project folder under git themselves.

### 4.3 Test plugins

A kind of test is one folder with three files (APP-9):

```text
bending/
├── test.toml     # what the test is: its settings, and what it measures
├── loading.py    # how YADE carries it out
└── results.py    # how the curve becomes numbers, and which settings clash
```

The contract, `docs/interfaces/test-plugin.md`, says exactly what each holds
(decision 0031). For example, shortened:

```toml
format = "test-plugin/1"
name = "Three-point bending"
specimen = "box"

[settings.span]
label = "Span"
meaning = "Distance between the two supports."
unit = "m"
shown_in = "mm"
default = 0.150
min = 0.010

[measures.force]
label = "Force"
meaning = "The force of the load on the prism."
unit = "N"

[results.bending_strength]
label = "Bending strength"
meaning = "Largest tensile stress in the prism, from the peak force."
unit = "Pa"
shown_in = "MPa"
```

Values are in SI units, as in every config file (EXP-2). `shown_in` names the
unit that the app shows.

`test.toml` gives limits for one setting at a time. Checks between two, such as
not stopping before the platens are seated, are a function in `results.py` (the
project lead, 2026-12-26). It runs in the engine, so the app asks forge for it.

- **APP-36:** forge MUST be able to describe a test from its `test.toml` alone,
  without running its code. So a user can look at a test that someone sent them
  before trusting it.
- **APP-37:** Both scripts MUST run only in the sealed engine, since either may
  come from someone else. `loading.py` runs inside YADE, and `results.py` MUST
  NOT import it (ARCH-1). A change to `loading.py`, or to the names or the order
  of the measures, makes the test's simulations stale (EXP-7). A change to
  `results.py` only means computing the results again (DATA-7).
- **APP-38:** Compression becomes the first plugin. In the same environment, it
  MUST give the same `series.csv` as before, to the byte, for M1's stored runs.

**Users' own scripts,** in 1.1 (§1.6), use the same folder. Many YADE scripts
build their own specimen and material. For those, `test.toml` says
`specimen = "own"`, and forge leaves that part to the script. forge can't vouch
for what such a test measures, and the app says so (§2.3).

### 4.4 Contracts to write before the code

ARCH-10 asks for each of these before either side is built:

| Contract | Where |
|---|---|
| what each command answers in JSON | `schemas/` |
| the project folder, and the exported file | `docs/interfaces/project-folder.md`, new |
| a test plugin's three files | `docs/interfaces/test-plugin.md`, and a schema for `test.toml`: written, decisions 0031 and 0032 |
| the snapshots of a specimen | `docs/interfaces/run-directory.md`: written, decision 0033 |
| opening and sealing the engine in WSL | `docs/interfaces/host.md` |

### 4.5 Open questions

1. **To try on the project lead's Windows computer,** before the window starts a
   study there (decision 0034):
   - do simulations go on once the app is closed? WSL may shut its Linux system
     down with the program that opened it;
   - does *Stop* reach forge through WSL?
   - how fast are simulations, and reading files that Windows and Linux share?
   - how long does checking the engine take (APP-33)?
2. **How is a plugin from a stranger contained?** The engine has no network, but
   a script that runs in it can write into the project folder and the data
   store. It has to be settled before users can bring scripts, in 1.1.
3. **How does a user free up disk space?** `forge clean` is planned for M3
   (DATA-4). With snapshots, a user may need it sooner. A first idea of their
   size: 50,460 spheres with their radius, damage and stress took 3.4 MB in one
   VTK file, without bonds. A hundred such snapshots would take 340 MB for each
   simulation. Measured since, with bonds: 124 kB for 1,051 spheres, so 7 to
   9 MB for one of M1's runs, and by estimate up to 700 MB with 50,000 spheres
   (decision 0033).

## 5. How it's verified

Agreed with the project lead on 2026-12-25.

The methods are those of the project spec's Appendix A: **T**, an automated
test; **I**, a review by a person or a read-only agent; **D**, shown once, at
the point named.

### 5.1 Kinds of tests

forge's side of each contract is tested as forge is today, in `tests/`. In the
table of §5.2, *unit*, *simulation* and *code check* mean the project spec's
kinds. The app adds three:

| Kind | What it does | Needs the engine | When |
|---|---|---|---|
| *Screen* | opens the app's real windows, then clicks and types as a user would. A stand-in gives forge's answers | no | before each commit that touches `app/`, and on every push, on the three systems |
| *Whole path* | the installed app with the real engine, from an empty project to a report, on a very small study | yes | at each milestone gate and before each release, on the three systems |
| *Trial* | a person installs the app on an ordinary computer, and follows a written list | yes | before each release, on the three systems |

- **The stand-in can't drift from forge:** its answers and forge's are checked
  against the same schemas (APP-30).
- **Where the whole path runs.** GitHub's Linux machines can run the engine. Its
  Macs can't: they don't allow a virtual machine inside another. Its newest
  Windows machines have WSL 2, but GitHub doesn't promise that it works. So the
  Mac's runs on the project lead's Mac, and Windows' on their computer if
  GitHub's won't do.

### 5.2 Each requirement

| Requirement | Method | How |
|---|---|---|
| APP-1 | T, I | screen: for each action, the stand-in receives exactly the command that *Show commands* shows; whole path: the same files, run from the command line, give the same run IDs; review: `app/` computes no result |
| APP-2 | T, I | code check: only the module that downloads can use the network; whole path: once set up, everything works with the network cut off; review: what's downloaded, and from where |
| APP-3 | T | screen: a material shows its marks wherever it appears; unit: every kind of export holds them, and a learned value without its uncertainty is an error |
| APP-4 | T | screen and unit: as APP-3, for the calibration's conditions and *trusted* |
| APP-5 | T | screen: a material that missed its targets, and one that isn't trusted, can be exported and simulated with |
| APP-6 | T | whole path: on a computer without git and without forge-yade's repo |
| APP-7 | T, D: release | the screen tests, on the three systems; a trial on each |
| APP-8 | T | code check: no name that `forge list` gives is written in `app/`; screen: a made-up material and a made-up test in the stand-in's answers get their forms, axes and results |
| APP-9 | T | unit: forge's own tests and a user's load through the same code; simulation: compression and bending, each as a plugin |
| APP-10 | T | screen, in version 1: every step works, and nothing offers machine learning; screen, from version 2: every step works without it, and no learned value shows before its check on simulations it hasn't learned from; unit, from version 2: learning reads only the project's simulations. The prediction spec adds its own |
| APP-11 | T | screen: every mark shows its words |
| APP-12 | T | screen: the app is killed on each screen and opened again, and nothing entered is lost; closing it during simulations asks; whole path: killed during simulations, it loses none that finished |
| APP-13 | T, I | unit: each kind of failure has its three answers, and an unknown one leads to the log; review: the messages, by someone who didn't write them |
| APP-14 | T | screen: anything estimated at over a minute says so first; a simulation's progress never shows a percentage |
| APP-15 | T | screen: every action, with the keyboard alone; every screen at 1280 × 800, with the longest names |
| APP-16 | T | unit: a lab number used both to set and to check is refused; values held fixed keep their sources; freeing more values marks the material |
| APP-17 | T, D: M2 | unit: which ways are offered, and in what order, for each case; a material calibrated by rule, confirmed on packings that weren't used to calibrate it |
| APP-18 | T | screen: a lab dataset that doesn't say where strain was measured brings up the question; simulation: in a specimen stretched evenly, the strain inside is the one imposed |
| APP-19 | T | unit: the three verdicts on made-up results, the borderline ones included; a tolerance or number of specimens changed after the start is in the report |
| APP-20 | T | unit: each of the three groups of changes gets its mark, and the study still runs |
| APP-21 | T | whole path: writing to forge's code from inside the engine fails; a copied test can be changed, and runs |
| APP-22 | T | unit: a download that's damaged or cut short is refused, and can be started again |
| APP-23 | T | unit: every result names the app's version and the engine; an update leaves every file of a data store as it was, and marks what's now older |
| APP-24 | T | whole path, on each system: from inside the engine, reaching the network fails, and so does reading or writing a file outside the folders allowed |
| APP-25 | D: release | `forge compare` on a reference study made on each system. Its report is kept in `docs/` |
| APP-26 | T, D: M2 | simulation: a snapshot, read back with VTK, holds YADE's own positions, sizes and bonds; ParaView opens one |
| APP-27 | T, I | screen: a new version is announced, and nothing is downloaded until the user agrees; review: every released version can still be downloaded |
| APP-28 | D: release | a trial from an account that isn't an administrator's, on each system |
| APP-29 | T | code check: import rules |
| APP-30 | T | unit: the answers of every command, and the stand-in's, validate against their schemas |
| APP-31 | T | whole path, on each system: the app is killed while simulations run. They finish, and the app shows them when it opens again |
| APP-32 | T | unit: how many simulations run at once, on computers with 1, 2, 4 and many cores |
| APP-33 | T | whole path, on Windows: a file of the engine is changed. The app notices when it starts, and puts the original back |
| APP-34 | T | unit: a project exported, then imported into an empty data store, gives the same files; the project folder never holds a simulation |
| APP-35 | T | unit: files changed after a study started; its copy still holds the old ones, and can be brought back |
| APP-36 | T | unit: a test whose two scripts fail as soon as they run can still be described |
| APP-37 | T | code check: import rules; unit: a run's fingerprint changes with `loading.py` and with the measures' names, and not with `results.py`; whole path: neither script can reach the network or the user's other files |
| APP-38 | T, D: M2 | regression: the reference compression study still gives its values; M1's ten runs, made again with the plugin, give the same `series.csv` by checksum |

### 5.3 The success test

It decides whether the app does what it's for (§1.5), and no automated test can
stand in for it.

- **Who:** at least one person who knows DEM and had no part in building
  forge-yade. I suggest that they use Windows, as most people do.
- **What they get:** the link to download the app, and its documentation. Nobody
  helps them.
- **What they do:** everything in §1.5's success test, with a material of their
  own, on their own computer.
- **It passes** if they finish the same day. Whether or not they do, we write
  down how long each step took and every place where they got stuck, and keep it
  in `docs/`, without their name unless they agree.

### 5.4 What comes first

The parts that could change the design are tried before the rest is built:

1. **On Windows:** the four questions of §4.5.
2. **VTK's speed:** 50,000 spheres in a Qt window, on the project lead's Mac. It
   passes at 20 pictures a second or more while the specimen is turned. **Passed
   on 2026-12-25,** on an M4 Pro, in a window of 1280 × 800 points:

   | 50,460 spheres | Pictures a second | Slowest 5% |
   |---|---|---|
   | turning | 277 | 185 |
   | turning, moving and changing colour | 227 | 159 |
   | turning, cut open | 272 | 133 |

   These draw each sphere with `vtkOpenGLSphereMapper`. Drawing them as small
   meshes gave 127 to 191. 147,059 bonds gave 670 while turning. The spheres
   were made up, on a slightly uneven grid, and the reading of files from a
   running simulation wasn't tried.
3. **Compression as a plugin, alone,** compared with M1's runs (APP-38). It has
   to come before the strain inside the specimen, which adds a column to
   `series.csv`: after that, the files can't be the same.
4. **Snapshots** (decision 0033).

After the fourth come the window, bending, the strain inside the specimen, the
calibration part of the studies spec, and the Calibrate screen, in that order
(decisions 0029 and 0034). The demo paper's ten runs are made again after the
strain inside. The Windows trials have to be answered before the window starts a
study on Windows.

### 5.5 Open question

**Who takes the success test?** Finding them takes time, so it's worth asking
early.

## 6. Edits the project spec needs

Collected as the sections were written. Editing the project spec itself waits
for the project lead's go. Until then each edit counts as made once the unit
that needs it has been approved (decision 0029).

| Where | What changes | From |
|---|---|---|
| Section 12, RISK-6 | the app and test plugins move to M2, which isn't done until the app's version 1 is. Prediction gets a later milestone. The text still says that nothing is built for G6 before M4, which decision 0029 replaced | §1.1, §1.6, decisions 0028 and 0029 |
| G5, CONCEPT-2 | independence from the kind of test joins independence from the material | APP-8, APP-9 |
| ARCH-4, ARCH-5, sections 5.3 and 5.5, EXP-6 | tests become plugins, with a contract of their own, and forge's are in `catalog/tests/`. `sim/protocols/` is gone. A plugin's `loading.py` and the names of its measures count in a run's fingerprint | APP-9, APP-37, decisions 0031 and 0032 |
| REPRO-8, PAPER-8 | an exhibit also depends on the `test.toml` and `results.py` of the tests that it shows | decision 0032 |
| NG2 | names this document. The app also reads results, to show them | §1.5 |
| Section 1.4 | a new stakeholder: DEM users from outside the project | §1.2 |
| Section 1.6, question 2 | answered: on their own machines | APP-2 |
| Section 1.6, question 3 | answered: the user, whoever they are | APP-5 |
| G6, and point 3 of 0023 | say that forge gives no answer outside the validated range. APP-5 marks instead of refusing. To settle when design briefs come | APP-5 |
| Glossary | gains *app*, *project folder*, *plugin*, *mark*, *trusted*, *engine* and *prediction* | the introduction, APP-6, APP-9, §2.3, §2.5, decision 0028 |
| ENV-6, sections 5.1 to 5.5 | the app is a new component on the host, where only the `forge` script runs today, and a new interface. A user's computer needs no git, and on Windows no container runtime | APP-1, APP-6, §3.2 |
| ENV-9, the host contract | on Windows, the engine runs in WSL. The app starts it and seals it | APP-24 |
| REPRO-9 | in a user's project, figures come from files saved with the results, not from files committed to git | APP-35 |
| CAL-4 | in a user's project, accepting a material writes its file there, and isn't a commit | APP-6 |
| DATA-9 | lab data typed into the app needs no import script | APP-6 |
| Sections 5.3 and 5.5, QUAL-9 | new contracts and new commands: `forge list`, and answers in JSON | APP-30, §4.4 |
| The data-store contract | the app makes the store, in a place of its own on each system | §4.2 |
| ENV-9, REPRO-7 | containers see only the repo and the data store today, and runs record the repo's commit. Both need the project folder and the app's copy of forge, with its version | APP-6, APP-21, APP-23 |
| Section 4.2 | Windows goes from "best effort, untested" to supported | APP-7 |
| Section 5.3, `CLAUDE.md` | `app/` joins the repo, and is developed outside the containers, in a virtual environment | §3.3 |
| Run-directory contract, DATA-5, simulation code | runs record snapshots of the spheres and their bonds, in VTK's formats instead of `.npz`. M1's stored runs become stale | §2.6, APP-26, decision 0033 |
| QUAL-4 | the dev image has VTK, for the tests only | decision 0033 |
| Decision 0011, compression's measurements | the strain is also measured inside the specimen, and gives a second stiffness | APP-18 |
| CAL-1, CAL-4 | one free value for each lab number. A target is met when the 90% interval is within the tolerance, not only the mean. "Can't tell yet" is a third verdict | APP-16, APP-19 |
| CAL-4, CAL-5 | calibration can go by a contact model's rule or, from version 2, learn from simulations that a project already holds, not only from rounds of its own | APP-10, APP-17 |
| CAL-3, DATA-9 | a lab dataset says where the strain was measured | APP-18 |
| CAL-7 | other packing settings are marked. Today planning fails without a reason | APP-20 |
| Section 8 | a report is written for each study | §2.6 |
| QUAL-4, QUAL-5, section 10.3 | the app's tests run outside the dev image, in the app's own virtual environment, on the three systems. Whole-path tests and trials join the integration tier | §5.1 |
| QUAL-11 | tests cite this document's requirements too, and `tools/check_spec.py` checks both | §5.2, decision 0031 |
