# Cellular concrete — Studies specification

- **Status:** section 1 is a first draft, for the project lead to revise. The
  others are a skeleton
- **Companions:** the project specification, `docs/spec/project.md`, called "the
  project spec" here; and the graphical interface's,
  `docs/spec/graphical-interface.md`

This document says what we want to learn about cellular concrete with
forge-yade, and in what order. The project spec says how forge runs the studies.

## Conventions

- Terms have the meanings of the project spec's glossary (CONCEPT-1), and
  keywords (MUST, SHOULD, MAY) are used as it uses them.
- A **stage** is one of the numbered sections below, except the last. It holds
  one or more *studies* in the glossary's sense, each answering one question.
- A section number alone (§1) is this document's.
- Each section ends with its open questions, if it has any.

## How the stages build on each other

The work is progressive. Each stage is complete in itself, and leaves something
that the next ones use. A stage is detailed when its turn comes, so what one
finds can change those after it.

Every stage asks the same three things:

1. **The method:** what in the result comes from DEM itself?
2. **The material:** what comes from the material?
3. **What it hands on:** what can the next stages rely on?

## 1. The specimen

First draft, for the project lead to revise. Every range and number of repeats
is a proposal.

### 1.1 What it asks

**How does what goes into a specimen shape the way it behaves?** Three things go
in: the method (spheres, shape, size, loading speed, chance), the solid (the
bonds between spheres) and the pores.

- **One test only: compression.** It's the only one that forge has today.
- **Trends, not strengths.** The material isn't calibrated yet, so every result
  is read against a reference specimen's. Stage 2 repeats the main trends with
  the calibrated material, since some may change.
- **One family at a time.** Five inputs at four values each make 1,024
  combinations. Only the inputs that turn out to matter are then combined.
- **The method comes first.** Otherwise an effect of the spheres could pass for
  an effect of the pores (§1.5 has a case).

### 1.2 What we look at

| What | How it's read | Recorded today |
|---|---|---|
| Strength, and the strain at the peak | from the curve | yes |
| Stiffness | from the platens, and inside the specimen | from the platens only |
| How it breaks | bonds broken against strain, and when the first one goes | each bond's damage, but no count |
| Where it breaks | broken bonds on the specimen, near pores, faces or platens | the same |
| How stress flows | each sphere's stress, and how unevenly it's spread | each sphere's stress, but no measure of spread |

**The curve after the peak is shown, not measured.** It still depends on the
loading speed and the damping (decision 0017).

### 1.3 The method

What in the result comes from DEM itself?

| Study | What varies | Proposed values |
|---|---|---|
| Packing | how dense the spheres are packed | solid fraction 0.60, 0.62, 0.64 |
| Sphere size | the spheres' mean width, in a 50 mm cube | 5, 4, 3 and 2 mm (10 to 25 across) |
| Specimen size | the cube's edge, with 5 mm spheres | 25, 50, 75 and 100 mm |
| Specimen shape | square or round, 50 mm wide; 50 or 100 mm high; platens with friction or without | all 8 combinations |
| Making | the cube grown in its box, or cut from a larger block | both |
| Loading speed | the strain rate, on the reference and on a specimen with pores | -0.1/s and -0.03/s |

What's known, all with M1's uncalibrated material:

- **Chance:** over 300 repeats, strength scatters by 3.8%, and stiffness from
  the platens by 8.5%. Measured inside, on ten runs, stiffness scatters by 1.1%.
- **So ten repeats** can tell two strengths apart if they differ by about 5%.
  Stiffness from the platens would need more than 45. Measuring it inside is
  worth having before this stage starts.
- **Loading speed:** at -0.1/s, the solid's strength and stiffness are within
  0.2% of what they are at -0.03/s (decision 0017). Nobody has checked that with
  pores or finer spheres.
- **Packing:** M1's recipe, at 0.60, fails with spheres 3 mm wide. At 0.62 they
  hold, but settle slowly. A recipe that works at every size comes before
  anything else here.

**Shape has an expected answer.** In ordinary concrete, a cylinder twice as high
as it's wide is about 20% weaker than a cube, largely because friction at the
platens holds a cube together. If the model is right for that reason, the shapes
should come much closer once the platens have no friction. Cellular concrete may
behave otherwise: one study of foamed concrete found cube and cylinder
[about equal](https://cendekia.unisza.edu.my/neuaxis-e/Record/usm-38855/Description).

### 1.4 The solid

What do the bonds' values do to the whole? Each varies alone around the
reference, at one value below and one above, in a specimen without pores:

| Value | What it stands for |
|---|---|
| Cracking strain (`eps_crack_onset`) | how far a bond stretches before it starts to crack |
| Ductility (`rel_ductility`) | how slowly it lets go after that |
| Cohesion (`sigma_t`) | its strength in shear |
| Friction angle (`friction_angle`) | how much pressing it together helps against shear |
| Shear stiffness ratio (`poisson`) | how stiff it is sideways, against lengthwise |
| Reach (`interaction_radius`) | how far apart two spheres can be and still be bonded |

- **The bonds' stiffness isn't in the list.** If the cohesion follows it, it
  should only set the scale of the stresses. One run checks that.
- **What we want is a map:** which value drives strength, which drives
  stiffness, which drives the way it breaks. Stage 2 then calibrates by reading
  it backwards.

### 1.5 The pores

How do the pores change the whole, with the solid unchanged? Each varies alone,
around 20% of pores of 12.5 mm, placed at random:

| What varies | Proposed values |
|---|---|
| How much | 0, 10, 20 and 30% of the specimen's volume |
| How big | 12.5, 15 and 20 mm |
| How placed | at random, or evenly spaced |
| What shape | round, flattened along the load, or stretched along it |

**What the trials of 2026-12-23 found.** They were throwaway runs, on two to
four packings each, loaded ten times faster than M1's:

- **Strength falls too fast.** The model's follows density to a power of about 4
  or more, and real AAC's to 1.5 to 2.6. No single value of the solid mended it.
- **The cause seems to be how the model breaks.** With breaking switched off,
  stiffness follows a power of 2.4. Finding out why is this section's main
  question.
- **Bonds that reach across a pore hide the effect.** They have to be cut.
- **Coarse spheres exaggerate it.** With the same pores, 12.5 mm wide:

  | Sphere width | Spheres across a pore | Power, strength | Power, stiffness |
  |---|---|---|---|
  | 6.25 mm | 2.0 | 6.1 | 7.6 |
  | 5.0 mm | 2.5 | 6.0 | 4.8 |
  | 3.0 mm | 4.2 | 4.6 | 3.4 |
  | 2.1 mm | 6.0 | 4.4 | 2.5 |

**These aren't AAC's own pores.** In [one
AAC](https://doaj.org/article/d5d84eefdff249a696de59c2c5b1f07d), most were under
1 mm wide. With six spheres across each, a 50 mm cube would take about 30
million spheres, and a run with 50,000 already takes about 14 hours. So this
section studies proportions: how much, how big against the specimen, how placed.

**The closest work we found** also uses YADE and CPM, on foamed concrete
([Abou-Nouh et al. 2025](https://www.mdpi.com/2673-7108/5/1/15)). It reports
higher strength with finer spheres and with evenly spread pores. We found no
word in it on bonds that cross a pore, in the part that we could read.

### 1.6 Order and cost

1. **Packing,** then sphere size. They give the reference specimen.
2. **Specimen size, shape and making,** on spheres of 5 mm.
3. **The solid,** on spheres of 5 mm.
4. **The pores,** on spheres of 3 mm, with four or more across each pore.
5. **Combinations** of whatever mattered most.

Estimates for ten repeats each, one simulation at a time on the project lead's
Mac, scaled from the benchmark. Several at once take less:

| Part | Computing time |
|---|---|
| The method | about 70 h, more than half of it for the 2 mm spheres |
| The solid | about 10 h |
| The pores | about 55 h |
| Combinations | unknown until the rest is done |

### 1.7 What it hands on

- **A reference specimen:** its shape, size, spheres and packing. It has to
  suit the later stages too, since calibrated values hold for one sphere size
  and one packing density. Bending's specimen has four times the volume: with
  3 mm spheres, that's about 20,000 of them, and two to three hours a run.
- **How many repeats** a study needs.
- **The map** from the bonds' values to the specimen's behaviour.
- **The fewest spheres** that a pore needs across it.
- **What belongs to the method,** and mustn't be read as the material.

### 1.8 Open questions

1. **With finer spheres, what stays the same: the bonds' values, or the energy
   that a crack takes?** It can't be both, because the ductility depends on the
   sphere size. Suggested: try both, on two sizes.
2. **Is a specimen grown in its shape, or cut from a block?** Labs cut theirs.
   Cutting gives every shape the same packing, but rougher ends. Suggested: cut
   them all, once the *making* study has shown what cutting changes.
3. **When is a result settled?** The tolerance has to be fixed before the runs
   (CAL-11), and it's the project lead's to set. Suggested: 5%, about what ten
   repeats can tell.
4. **What if strength never settles as the spheres get finer?** Suggested: the
   sphere size then counts as part of the material, and stays fixed.
5. **Do we compare CPM with another contact law?** Suggested: yes, after the
   pores, if strength still falls too fast. The cause seems to be how the model
   breaks, and that's what another law would change.
6. **Which lab results on shape do we compare with?** Suggested: [Jasiński et
   al. 2019](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6385005/), who tested AAC
   as cubes, cuboids and cylinders. Not read in full yet.

## 2. Compression

- **Asks:** can the model match a real material's strength and stiffness?
- **Hands on:** a calibrated material.

_TBD_

## 3. Bending

- **Asks:** does that material predict a test that it wasn't fitted to?
- **Hands on:** how far the material can be trusted, or what to mend.

_TBD_

## 4. Heat alone

- **Asks:** how does heat spread through the specimen, and does it crack?
- **Hands on:** a specimen that can be heated.

_TBD_

## 5. Heat and load

- **Asks:** how much strength is left during heating, or after it?
- **Hands on:** to be settled.

_TBD_

## 6. Code changes in forge-yade

Every change to forge-yade's code that a stage needs is noted here. Noting one
doesn't approve it: each is still proposed as a unit of its own.

**The direction** (the project lead, 2026-12-31): forge opens to everything that
YADE offers, through its interface, for any simulation. Specimens come first.

| Change | For | Where it stands |
|---|---|---|
| Specimens in YADE's other shapes, a cylinder first | §1.3 | not discussed yet |
| Specimens cut from a larger block | §1.3 | not discussed yet |
| A packing recipe that works with finer spheres | §1.3 | tried on 2026-12-23, not settled |
| Strain measured inside the specimen | §1.3 | proposed on 2026-12-26, with two questions open |
| Pores in a specimen, with the bonds across them cut | §1.5 | tried on 2026-12-23, in throwaway scripts |
| Measures of the breaking and of the stress inside: bonds broken, where, and how unevenly stress is spread | §1.2 | not discussed yet |
| Another contact law beside CPM | §1.8 | only if the pores call for it |
| Bending, as a plugin | §3 | planned (decisions 0029 and 0034) |
| Heat: conduction and expansion | §4 | not discussed yet. YADE has an engine for it, which our arm64 image was built without |

_TBD_
