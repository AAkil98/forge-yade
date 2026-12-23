# Cellular concrete — Studies specification

- **Status:** draft. Section 1 of 7 is written; nothing here is agreed yet
- **Companion:** the project specification, `docs/spec/project.md`, called
  "the project spec" here

This document says what we want to learn about cellular concrete with
forge-yade, and which studies will show it. The project spec says how forge
runs them.

## Conventions

- Terms have the meanings of the project spec's glossary (CONCEPT-1), and
  keywords (MUST, SHOULD, MAY) are used as it uses them.
- This document's own requirements are numbered `CC-1`, `CC-2` and so on. Every
  other ID is the project spec's.
- A section number alone (§1.2) is this document's.
- Each section ends with its open questions, if it has any.

## 1. Purpose & questions

### 1.1 Purpose

Cellular concrete gets lighter by holding more air, and loses strength and
stiffness as it does. Laboratories have measured that trade-off for decades.
A model that can predict it could test a new density or pore structure before
anyone casts it. A model fitted again at each density can't: it repeats what
it was told.

The first material is autoclaved aerated concrete (AAC) of about 500 kg/m³,
the density at which independent measurements agree best (§2).

### 1.2 The first paper's question

> **Can one solid, calibrated once, predict the strength and stiffness of AAC
> at other densities, when only the volume of voids carved out of it changes?**

It breaks down into three, in this order:

1. **Calibration.** With voids carved in, can one set of CPM values match the
   strength and the stiffness of AAC at about 500 kg/m³ at the same time?
2. **Prediction.** With those values unchanged, does changing only the void
   volume predict AAC at other densities, within tolerances set beforehand?
3. **Robustness.** At the same void volume, how much do the size and the
   layout of the voids, and the size of the spheres, change the answer?

- **CC-1:** The solid's CPM values and its packing recipe MUST be the same at
  every density. Only the voids change. A density for which anything else was
  adjusted is a calibration, and MUST NOT be reported as a prediction.

### 1.3 The idea, and what it assumes

The specimen is a packing of bonded spheres with spherical voids carved out of
it: every sphere whose centre lies in a void is removed. In the project spec's
terms, the voids are explicit pores, and every smaller pore is homogenized.
The solid therefore stands for more than AAC's pore walls. It stands for the
walls and all the pores too small to carve.

The density follows from the void volume. If the solid's bulk density is ρₛ and
voids take up a share v of the specimen, then ρ = ρₛ (1 − v). For example, if
500 kg/m³ is modelled with 30% of voids, then ρₛ is about 714 kg/m³. The same
solid then covers densities up to 714, where no voids are left.

This rests on three assumptions, which the paper has to state and, where it
can, test:

- **The solid is the same at every density.** Real producers change the mix as
  well as the air. Data from a single producer limits this, but doesn't remove
  it. Question 2 tests it indirectly.
- **Voids much larger than AAC's pores can stand for them.** AAC's pores and
  walls are too fine for a whole specimen: walls under 0.15 mm would take 10⁸
  spheres or more. Ours are a few millimetres wide. Question 3 tests this.
- **Spheres are the right shape,** and moisture and the direction of rise can be
  left out. The model has neither, so targets must state both (§2).

### 1.4 What would answer it

Each outcome is a result, and gets reported (CAL-10):

| Outcome | What the paper can say |
|---|---|
| No set of values matches strength and stiffness together | CPM with voids can't represent AAC as it stands. The paper shows by how much, and which limit of CPM causes it. No predictions are made |
| Calibrated, but the predictions miss | void volume alone doesn't explain the effect of density in this model |
| Predictions hold, but only for one void size | void size acts as a fitted parameter. The claim is limited to that size |
| Predictions hold, and void size matters little | one calibrated solid predicts the effect of density, within the range tested |

What the predictions can be compared with is uneven:

- **Strength: good.** Two published series each give the compressive strength at
  four densities, measured by one team in one way:
  - [Michelini et al. 2022](https://ojs.cvut.cz/ojs/index.php/APP/article/view/7993):
    1.93, 2.56, 3.94 and 5.49 MPa at 295, 346, 506 and 588 kg/m³;
  - [Jasiński et al. 2019](https://www.mdpi.com/1996-1944/12/3/389):
    2.88, 3.59, 4.95 and 8.11 MPa at 397, 492, 599 and 674 kg/m³.
- **Stiffness: weak.** Neither series measured it. What we have is RILEM's
  relation, which allows ± 500 MPa, and American data from several producers.
  A stiffness prediction can be shown to be plausible, but hardly tested.

The strength data can tell a real prediction from a trivial one. From 506 to
588 kg/m³, density rises by 16% and strength by 39%. A model whose strength only
followed its density would miss that.

- **CC-2:** The void size, the void layout and the sphere size MUST be reported
  with every result obtained with carved voids, with how much each changes it
  (question 3).

### 1.5 What it leaves out

- **The crushing plateau after the peak.** Voids may produce one, and the
  project spec looks at the curve after the peak at M2 (RISK-1). This paper
  makes no claim about it.
- **Real pore shapes from CT scans, and pores at their real size.** They're a
  candidate for a second paper, which would probably need a cluster.
- **Foamed concrete.** It's the fallback if AAC's data proves too thin (§2).
- **Lab tests of our own.** Every target is a published value.

### 1.6 What's known so far

- **Carving works in our environment.** On 2026-12-23, YADE's `pack.inSphere`
  carved voids out of one of M1's packings. Equal voids that don't touch,
  placed at random, stopped at about 30% of the volume. More needs voids of
  mixed sizes, or voids that overlap (§4).
- **M1's spheres are too coarse for it.** With voids of 6 mm at 30%, only 4% of
  M1's spheres, 5 mm wide, lie wholly outside the voids. Finer spheres need a
  new packing recipe, since M1's doesn't settle with them (§4).
- **Without voids, M1's solid is about 1.8 times too strong** for AAC 500, with
  values taken from the literature (decision 0017). Whether voids help is
  untested.
- **Nothing is inherited.** The project lead's earlier experiments with carved
  voids are lost (2026-12-23). Everything here is built and tested afresh.
- **Others have carved voids in YADE's CPM.** [Abou-Nouh et al.
  2025](https://www.mdpi.com/2673-7108/5/1/15) did so for foamed concrete, with
  values close to YADE's for ordinary concrete. Their strength rises with the
  size of the specimen, while experiments show it falling. We found no
  particle model of AAC, and none that calibrates a solid once and then
  predicts other densities.

### 1.7 Open questions

1. Is the question new? The search so far is thin. Abou-Nouh et al. was read
   through a summary, and the closest other work (Nguyen et al., 2017 and
   2019) only as abstracts. They must be read in full before the paper claims
   to be first.
2. Is there a series that measured both strength and stiffness at several
   densities, from one producer? It would turn the stiffness prediction into
   a real test.

## 2. The material & its targets

_TBD_

## 3. The model

_TBD_

## 4. Specimens & tests

_TBD_

## 5. Studies

_TBD_

## 6. Tolerances & margins

_TBD_

## 7. Data, risks & open questions

_TBD_
