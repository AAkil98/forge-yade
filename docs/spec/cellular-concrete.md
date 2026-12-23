# Cellular concrete — Studies specification

- **Status:** draft. Sections 1 and 2 of 7 are written. The project lead
  approved section 2 on 2026-12-23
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
  it (§2.1). Question 2 tests it indirectly.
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

What the predictions can be compared with is uneven (§2.2):

- **Strength in compression and in bending: good.** One team measured both, on
  one producer's AAC, at four densities. A second team measured compression at
  four densities of another producer's.
- **Stiffness: thin.** It was measured at only two of those densities, on three
  cores each.

The strength data can tell a real prediction from a trivial one. From 506 to
588 kg/m³, density rises by 16% and compressive strength by 39%. A model whose
strength only followed its density would miss that.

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
  values taken from the literature (decision 0017).
- **Voids bring strength and stiffness into proportion.** In a throwaway trial
  on 2026-12-23, M1's material was tested with 10%, 20% and 30% of its volume
  carved out, on four packings. AAC at 506 kg/m³ has a strength of 2.5
  thousandths of its stiffness. M1's solid gave 3.7, and with 20% to 30% of
  voids 2.7 to 2.4. So question 1 looks within reach for these two targets.
  Bending is untested.
- **But strength falls too steeply as voids are added.** In the same trial it
  followed (1 − v) to the power 4.3 to 4.8, and stiffness 3.1 to 3.6. AAC's
  strength follows its density to a power of 1.5 to 2.6, in both producers' data
  (§2). As it stands, a model calibrated at 506 kg/m³ would predict 7.3 to 8.2
  MPa at 588, where 5.49 was measured, and the answer to question 2 would be no.
  - Void size isn't the cause: voids of 6, 10 and 15 mm gave much the same.
  - Nor, mainly, are coarse spheres: with spheres of 3 mm instead of 5, on two
    packings, the powers were 4.1 to 4.9 and 3.1 to 3.5.
- **Nothing is inherited.** The project lead's earlier experiments with carved
  voids are lost (2026-12-23). Everything here is built and tested afresh.
- **Others have carved voids in YADE's CPM.** [Abou-Nouh et al.
  2025](https://www.mdpi.com/2673-7108/5/1/15) did so for foamed concrete, with
  values close to YADE's for ordinary concrete. Their strength rises with the
  size of the specimen, while experiments show it falling. We found no
  particle model of AAC, and none that calibrates a solid once and then
  predicts other densities. A finite-element study did look at how the size
  and arrangement of pores affect AAC's strength ([Schneider et al.
  1998](https://doi.org/10.1557/PROC-521-21)).

### 1.7 Open questions

1. Is the question new? The search so far is thin. Abou-Nouh et al. was read
   through a summary, and the closest other work (Nguyen et al., 2017 and
   2019, and Schneider et al., 1998) only as abstracts. They must be read in
   full before the paper claims to be first.

## 2. The material & its targets

The project lead approved these values on 2026-12-23. Tolerances are set in §6.

### 2.1 The material

The material is commercial AAC from one producer, tested at the University of
Parma and published in two papers:
[Michelini et al. 2022](https://ojs.cvut.cz/ojs/index.php/APP/article/view/7993)
and [Ferretti & Michelini 2021](https://www.mdpi.com/2071-1050/13/23/13186).
The values below were checked against both on 2026-12-23. This AAC was chosen
for three reasons:

- **One producer, and only the air changes.** All four densities were made from
  the same kinds of raw materials and autoclaved the same way, for 11 h at
  180 °C and 12 bar. The paper says that density was changed mainly through the
  air pores, by the amount of expanding agent. That's the first assumption of
  §1.3, stated for this product.
- **Several properties of the same material,** in compression, bending and
  fracture.
- **Ordinary lab tests,** apart from fracture energy. G6 asks for that (decision
  0023).

- **CC-3:** All of a material's calibration targets MUST come from one
  producer's product. A value from anywhere else MUST be named as such, with
  the reason.

### 2.2 What was measured

| Oven-dry density | Compressive strength | Bending strength | Stiffness | Fracture energy |
|---|---|---|---|---|
| 295 kg/m³ | 1.93 MPa (4%) | 0.65 MPa (13%) | 0.80 GPa* | 2.0 N/m* |
| 346 kg/m³ | 2.56 MPa (3%) | 0.77 MPa (8%) | not measured | 3.0 N/m* |
| **506 kg/m³** | **3.94 MPa (8%)** | **1.13 MPa (5%)** | **1.56 GPa*** | 4.4 N/m* |
| 588 kg/m³ | 5.49 MPa (8%) | 1.44 MPa (5%) | not measured | 5.5 N/m* |

Scatter is in brackets, as the deviation over the mean. Values marked * were
read from a graph, since the papers don't print them.

- **Compressive strength:** 100 mm cubes, loaded at 0.05 MPa/s across the
  direction of rise, at 6 ± 2% moisture. At least 18 cubes for each density.
- **Bending strength:** prisms of 50 × 50 × 200 mm in three-point bending over a
  span of 150 mm, at the same moisture. 18 prisms for each density.
- **Stiffness:** cores 100 mm wide and 300 mm high, dried at 50 °C, with strain
  measured on the core itself, between 2% and 33% of its strength. Three cores
  for each density: 1.47, 1.57 and 1.65 GPa at 506 kg/m³, and 0.65, 0.74 and
  1.02 GPa at 295.
- **Fracture energy:** notched prisms in bending. Three for each density, though
  only two show in the graph at 506.

**One thing doesn't add up:** the graph places the lightest class's cores at 370
to 400 kg/m³, not 295. The papers don't say why, so the stiffness at 295
shouldn't be relied on until the authors explain it.

- **CC-4:** A value read from a graph MUST be marked as such wherever it's used,
  with how it was read. The authors' own numbers replace it once we have them.

### 2.3 What we fit, and what we predict

| Density | Role | Values |
|---|---|---|
| 506 kg/m³ | **calibration** | compressive strength 3.94 MPa, stiffness 1.56 GPa, bending strength 1.13 MPa |
| 588 kg/m³ | **prediction** | compressive strength 5.49 MPa, bending strength 1.44 MPa |
| 346 and 295 kg/m³ | **prediction, if we can reach them** | compressive and bending strength |

- **Three targets, because CPM has three main values to set:** `young` follows
  the stiffness, `eps_crack_onset` the strength in tension, and the friction
  angle the ratio of compression to tension. With two targets, many sets of
  values would fit equally well (RISK-5).
- **Bending sets the strength in tension** (the project lead, 2026-12-23). It's
  the only such test made on this AAC, and at all four densities, so it gives a
  second property to predict. It needs a new test protocol, on a specimen with
  four times the volume of M1's cube. Splitting would be cheaper to add, but no
  splitting value exists for this product.
- **Fracture energy isn't a target.** Ordinary labs don't measure it. It gives
  `rel_ductility` its starting value, and serves as a check.
- **The light densities need more voids** than equal ones can give. If 506 kg/m³
  is modelled with 30% of voids, 588 takes 19%, 346 takes 52% and 295 takes 59%.
  §4 decides whether that can be done.
- **The predictions come from the same papers as the calibration,** but from
  different specimens at different densities. The validation study records this,
  as CAL-9 asks.

### 2.4 How these tests differ from ours

CAL-3 asks for every difference, and why it's acceptable. §4 settles the ones
marked open.

| In the lab | In the model | What we do about it |
|---|---|---|
| 100 mm cubes | 50 mm cubes so far | open: smaller AAC specimens are usually somewhat stronger |
| stiffness from slender cores, dried, strain measured on the core | cubes, strain from the platens | open: model a core, or measure strain away from the platens |
| strength at 6% moisture, stiffness nearly dry | no moisture | state it. The dry density sets the void volume |
| loaded across the direction of rise | no direction | state it. Results hold for that direction only |
| loaded over about a minute | loaded in a fraction of a second | already checked: at -0.1/s the rate changes nothing that matters (decision 0017) |

### 2.5 Other data, as a check on the trend

- **A second producer.** [Jasiński et al.
  2019](https://www.mdpi.com/1996-1944/12/3/389) measured 2.88, 3.59, 4.95 and
  8.11 MPa at 397, 492, 599 and 674 kg/m³, on six dried 100 mm cubes each.
  Another product is another solid, so only the trend is compared: how strength
  changes relative to the class near 500. Both producers gain 38% to 39% by the
  next class up, for 16% more density in one and 22% in the other.
- **Stiffness, from elsewhere.** RILEM's relation gives 1.86 ± 0.5 GPa at
  506 kg/m³. An American product of 513 kg/m³ gave 2.03 GPa ([Argudo
  2003](https://utw10109.utweb.utexas.edu/pdfs/Argudo_Thesis_2003-08-01.pdf)).
  Our target of 1.56 GPa is within the first and below the second.

### 2.6 What this corrects in M1's material

M1's material, `aac-500-cpm`, was derived from less careful readings. It stays
as it is, as decision 0017 says, and calibration starts from the values above.

- **Its stiffness target, 2.0 GPa, is about 28% too high for this AAC.** It came
  from Argudo's relation between stiffness and strength. That was fitted to
  slender cores and prisms, and we gave it the strength of cubes. With the
  strength of the Parma cores, about 2.75 MPa, it gives 1.63 GPa, close to what
  was measured.
- **Its fracture energy, 6 N/m, came from a different product.** This one has
  about 4.4 N/m.
- **Its tensile strength, 0.40 MPa, came from American splitting tests.** This
  AAC was tested in bending instead.

### 2.7 Open questions

1. Will the Parma authors share the numbers behind their graphs, above all the
   stiffness of each core, and why the lightest cores are plotted so heavy?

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
