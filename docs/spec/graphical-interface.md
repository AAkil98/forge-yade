# Graphical interface — Specification

- **Status:** draft. Section 1 of 6 is written, and section 6 is started.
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
- **Later: people who don't know DEM** (G6). They would have to take the app's
  answer on trust, so they wait for a validated material and for a rule on who
  accepts it (§1.6).

### 1.3 The path, from start to finish

| Step | The user | The app |
|---|---|---|
| 1. Describe | enters the lab's numbers, how they were measured, and where they come from | checks them, and says what's missing or can't be used |
| 2. Propose | reads the proposal, and sets the tolerances | shows the proposed micro-parameters, how sure they are, and the strength and stiffness to expect |
| 3. Confirm | starts the simulations, and watches | runs the proposed values on new packings, and shows each specimen being loaded, with its curve beside the lab's numbers |
| 4. Decide | accepts or rejects the material | shows how far each target was missed or met. It offers to accept only a material that met them all (CAL-4) |
| 5. Export | takes the results away | writes the material, and a report with the fit, its limits and the record behind it |

- **It starts with two numbers:** strength in compression and stiffness, at one
  density. The studies spec decides which others follow.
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
- **APP-3:** The app MUST show which values are only proposed and which were
  confirmed by simulations. A proposed value MUST NOT appear without how sure
  it is, and can't be accepted or exported as a material.
- **APP-4:** Wherever the app shows a material, it MUST show the conditions it
  was calibrated for, and that it hasn't been validated when that's so (CAL-9).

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
- **Writing papers.** `forge paper` stays on the command line.

### 1.6 Open questions

1. **Where do a user's own files live?** Today materials, studies and lab data
   go into forge-yade's own repo. For someone who only uses the app, that
   breaks in three places:
   - runs from files that aren't committed can't feed a figure (REPRO-9), so
     step 5's report couldn't show any;
   - accepting a material means committing a catalog entry (CAL-4);
   - importing lab data takes a script in the repo (DATA-9).

   I suggest a project folder for each user, apart from forge-yade's repo and
   with its own git history, which the app keeps for them. This changes the
   project spec's rules on where configs live, so it comes first in §4.
2. **Does the surrogate model come already trained?** What it learns, how
   micro-parameters set strength and stiffness, doesn't depend on the user's
   numbers. Trained once by us and shipped, it could propose values in seconds
   (step 2). Trained by each user, it needs many simulations first. I suggest
   shipping it. The machine learning spec decides.
3. **Which computers?** forge runs on Macs and on Linux. Windows is untested,
   and many engineers use it. I suggest Mac first, then Linux, and Windows once
   someone needs it.
4. **Who accepts a material for a user who can't judge it?** Not needed for the
   first users, who can. It has to be answered before the app is offered to
   people who don't know DEM.

## 2. Screens

_TBD_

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
| Section 1.6, question 3 | answered for users who know DEM. Open for the others | §1.6 |
| Glossary | gains *app* | the introduction |
| ENV-6, sections 5.1 to 5.5 | the app is a new component on the host, where only the `forge` script runs today, and a new interface | APP-1 |
| CAL-4, DATA-9, REPRO-9 | depend on where a user's files live | §1.6 |
