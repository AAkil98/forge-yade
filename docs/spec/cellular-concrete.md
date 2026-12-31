# Cellular concrete — Studies specification

- **Status:** sections 1 and 2 are first drafts, for the project lead to revise.
  Sections 3 to 5 are a skeleton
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

First draft, for the project lead to revise. The ranges are proposals. The rules
in §1.3, the comparison with lab results, and what happens after the pores were
settled with the project lead on 2026-12-31.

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
| Ductility | with finer spheres, kept as it is instead of following the rule below | 4 and 3 mm |
| Making | a cube with its sides cut, or grown in its box as today | both |
| Loading speed | the strain rate, on the reference and on a specimen with pores | -0.1/s and -0.03/s |

**The rules:**

- **Finer spheres keep the energy that a crack takes,** since that belongs to
  the material. A bond's ductility therefore follows the sphere size: 12 with
  spheres 5 mm wide, 15 at 4 mm, 20 at 3 mm and 30 at 2 mm. The rule comes from
  cracking in tension, and nobody has checked it for crushing.
- **The sides are cut, and the ends are grown.** A block is grown at the
  specimen's final height, then the square or the circle is cut out of it. The
  platens get flat ends, and both shapes can come from the same block. Cut sides
  are a little jagged, so the true width is uncertain by a fraction of a sphere,
  equally for both shapes. Two heights need two blocks.
- **A result is settled when it changes by less than 5%,** for strength and for
  stiffness measured inside the specimen (CAL-11). Every sphere size is compared
  with the finest, not with its neighbour, or small changes would add up unseen.
  The whole 90% interval of the change has to fit within the 5%. Otherwise the
  result is "not settled" or "can't tell", and no repeats are added afterwards.
- **The strain inside is measured over the middle half of the height,** away
  from the platens. On ten of M1's runs, the middle third or the middle 80% gave
  almost the same stiffness.
- **The reference takes the coarsest spheres that are settled.** If none are, it
  takes 3 mm, and the sphere size counts as part of the material.

What's known, all with M1's uncalibrated material and grown cubes:

- **Chance:** over 300 repeats, strength scatters by 3.8%, and stiffness from
  the platens by 8.5%. Measured inside, on ten runs, stiffness scatters by 1.1%.
- **So ten repeats** have about a 4 in 5 chance of showing that strength is
  settled when it is, and can tell two strengths apart if they differ by about
  5%. Smaller effects can be missed. Stiffness from the platens would need more
  than 45. Measuring it inside has to come before this stage starts.
- **Loading speed:** at -0.1/s, the solid's strength and stiffness are within
  0.2% of what they are at -0.03/s (decision 0017). Nobody has checked that with
  pores or finer spheres. The same packings serve both speeds, so three repeats
  are enough.
- **Packing:** M1's recipe, at 0.60, fails with spheres 3 mm wide. At 0.62 they
  hold, but settle slowly. A recipe that works at every size comes before
  anything else here.
- **Sphere size:** it mattered a lot in the throwaway runs of 2026-12-23. With
  the same values, ductility included, a cube without pores went from 4.1 MPa
  with 6.25 mm spheres to 8.3 MPa with 2.1 mm. Keeping the energy may reduce
  that, but strength may well not settle.

**Shape and size have lab results to compare with.** Jasiński, Drobiec and Mazur
([2019](https://www.mdpi.com/1996-1944/12/3/389)) crushed 494 cylinders and
prisms of AAC, beside standard 100 mm cubes, and fitted one curve to them. For
our specimens it gives:

| Specimen | Strength against a 100 mm cube | Against our 50 mm cube |
|---|---|---|
| Cube, 50 mm | 1.05 | 1 |
| Cylinder, 50 mm wide and high | 1.07 | 1.02 |
| Square prism, 50 mm wide, 100 mm high | 0.97 | 0.92 |
| Cylinder, 50 mm wide, 100 mm high | 0.97 | 0.92 |

- **For trends only.** We compare these ratios, never strengths, since the
  material isn't calibrated. Our 25 mm cube may be smaller than anything they
  tested.
- **AAC isn't ordinary concrete,** where the tall cylinder is about 20% weaker
  than a cube.
- **Smaller is stronger** in these tests. The closest YADE study (§1.5) reports
  the opposite in its model, so which way ours goes is worth knowing.
- **They don't say why.** We found nothing in the paper on friction at the
  platens, and its specimens were dry. Our runs without friction look for the
  reason.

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

- **The spheres are 5 mm wide throughout,** so the ductility's reference is 12.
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
- **Coarse spheres exaggerate it.** With the same pores, 12.5 mm wide, and the
  same ductility at every size, so part of this may be the energy changing:

  | Sphere width | Spheres across a pore | Power, strength | Power, stiffness |
  |---|---|---|---|
  | 6.25 mm | 2.0 | 6.1 | 7.6 |
  | 5.0 mm | 2.5 | 6.0 | 4.8 |
  | 3.0 mm | 4.2 | 4.6 | 3.4 |
  | 2.1 mm | 6.0 | 4.4 | 2.5 |

**If strength still falls too fast,** another contact law is tried after the
pores: JCFpm, whose bonds snap at once where CPM's weaken gradually.

- *Too fast* means that the whole 90% interval of the model's power lies above
  2.6, the top of what real AAC shows.
- Both laws first have to give the same strength and stiffness without pores.
- If JCFpm falls too fast as well, the cause lies in bonded spheres, or in how
  the pores are made. If it doesn't, the cause is CPM.

**If the sphere size never settled,** the main result is repeated once with 2 mm
spheres. The trend is claimed only if strength falls in the same way at both
sizes. Every result then names its sphere size.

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
5. **Combinations** of whatever mattered most, and JCFpm if it's called for.

Estimates for ten repeats each, three for the loading speed, one simulation at a
time on the project lead's Mac, scaled from the benchmark. Several at once take
less:

| Part | Computing time |
|---|---|
| The method | about 80 h, 30 of them for the 2 mm spheres |
| The solid | about 10 h |
| The pores | about 45 h |
| JCFpm, if it's called for | about 20 h, and the matching before it |
| The main pore result with 2 mm spheres, if it's called for | about 25 h |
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

1. **Which packing recipe works at every sphere size?** How dense, and how still
   the spheres must be before a test starts. The note at the end of §6 has a
   trial for it.
2. **Do the sources hold up when read in full?** The shape paper's coefficients
   reached us through an automatic summary, though they agree with the parts
   read word for word. The YADE study was read in part, and the pore sizes come
   from a search summary.

## 2. Compression

First draft, for the project lead to revise. Everything in it is a proposal, the
lab numbers to match above all: setting them is the project lead's decision.

### 2.1 What it asks

**Can the model match a real material's strength and stiffness, and how much
does that tell us?** Stage 1 looked at trends. This one gives the numbers a
meaning, by calibrating the bonds' values until the specimen behaves like one
real product.

- **The specimen has no pores at first.** Its solid stands for the whole
  material, air included. Stage 1's pores come back at the end (§2.5).
- **Calibrated isn't trusted.** Any model with enough free values can match two
  numbers. Whether this one predicts anything is stage 3's question.

### 2.2 The lab numbers

One commercial AAC, of 506 kg/m³ dry, tested at the University of Parma
([Michelini et al. 2022](https://ojs.cvut.cz/ojs/index.php/APP/article/view/7993),
[Ferretti & Michelini 2021](https://www.mdpi.com/2071-1050/13/23/13186)):

| | Lab's value | Measured on | How sure it is (90% interval) |
|---|---|---|---|
| Strength in compression | 3.94 MPa | at least 18 cubes of 100 mm | scatter of 8%, so the mean is known to about 3% |
| Stiffness | 1.56 GPa | 3 cores, 100 mm wide and 300 mm high | 1.47, 1.57 and 1.65 GPa, read from a graph, so the mean is known to about 10% |

- **Why this product:** it was also tested in bending, which stage 3 needs, and
  at three other densities, which could serve the pores later.
- **The stiffness is the weak number.** A match within 5% of it says little more
  than a match within 10%. The authors may share the numbers behind the graph.
- **Bending strength is kept back,** as the check in stage 3. It isn't used
  here.

### 2.3 The method

What in the match comes from DEM, or from testing otherwise than the lab?

| In the lab | In the model | What we'd do |
|---|---|---|
| 100 mm cubes | stage 1's reference, 50 mm wide | match on the reference, then crush the final material once as a 100 mm cube. The curve in §1.3 makes the smaller cube 5% stronger |
| Stiffness from slender cores, strain measured on the core | strain measured inside, over the middle half | the same place, so they can be compared. The shape differs |
| Stiffness taken between 2% and 33% of the strength | between 15% and 33% | use the lab's range, or show that it changes little (CAL-2) |
| About 6% moisture for strength, dry for stiffness | no moisture | say so |
| Loaded across the direction in which the material rose | no direction | say so. The match holds for that direction only |
| Loaded for about a minute | loaded for a fraction of a second | stage 1's check on loading speed |

The spheres, the packing and the cut sides are those of stage 1's reference. A
calibrated material holds for them only (CAL-7).

### 2.4 The material

**One value of the bonds is set for each lab number.** The others are held, with
their sources (APP-16):

| Lab number | What it sets |
|---|---|
| Stiffness | the bonds' stiffness (`young`) |
| Strength in compression | the cracking strain (`eps_crack_onset`), with the cohesion (`sigma_t`) in step |

| Held | At |
|---|---|
| Energy that a crack takes | 4.4 N/m, measured on this AAC and read from a graph. Today's material uses 6 N/m, from another AAC |
| Friction angle, shear stiffness ratio, reach | today's values: 0.675 rad, 0.2 and 1.5 |

**The way there is a rule, not a search:**

1. Crush the reference with today's values, on six packings.
2. Correct the values by how far strength and stiffness are from the lab's. The
   bonds' stiffness scales the specimen's. The bonds' stiffness and the cracking
   strain together scale its strength.
3. Work out the ductility again, since keeping the energy ties it to both
   (§1.3).
4. Repeat until both numbers are close. Two or three rounds should do.
5. Confirm on ten new packings that had no part in the correction.

**What's known.** On 2026-12-25, in throwaway runs with 5 mm spheres, one
correction went from 7.15 MPa and 2.81 GPa to 3.91 MPa and 1.54 GPa, on six
packings that it wasn't fitted on. That was with grown cubes and the ductility
kept at 12, so it has to be done again.

**When it's a match:** each number gets one of three verdicts, from the 90%
interval of the simulated mean and a tolerance of 5% (APP-19): *met*, *missed*
or *can't tell yet*. The verdict stands beside how sure the lab's own number is.

**What isn't matched:** the strain at the peak, and the curve after it, are
shown beside what's published. Real AAC is expected to crush progressively, and
the model breaks suddenly (decision 0017). The report says so.

### 2.5 What the match leaves open

**Two lab numbers can't fix every value.** Another friction angle or shear
stiffness ratio could match both numbers just as well. So three materials are
calibrated, not one:

- **the main one,** with the held values above. It's named before stage 3
  starts, and it alone makes the prediction;
- **two others,** with the held value that stage 1's map shows to matter most
  set lower and higher.

If all three bend alike, compression was enough. If they don't, stage 3 shows
how much compression left open. Choosing among them by how they bend would make
bending a fit, and another test would then have to check it.

**Stage 1's main trends are run again** with the main material: the tall
cylinder against the cube, and 20% of pores against none. It shows whether they
held only for uncalibrated values.

### 2.6 Order and cost

Estimates for 3 mm spheres, one simulation at a time on the project lead's Mac,
scaled from the benchmark. With 5 mm spheres they'd be about eight times
shorter:

| Part | Computing time |
|---|---|
| The main material: three rounds on six packings, then ten to confirm | about 17 h |
| The two others | about 35 h |
| The 100 mm cube, ten packings | about 50 h |
| Stage 1's trends again | about 15 h |

### 2.7 What it hands on

- **A calibrated material,** with its spheres, its packing, its two verdicts and
  the conditions it holds for.
- **Two others that match as well,** to show what compression can't tell.
- **How much the size of the cube matters,** once calibrated.
- **Which of stage 1's trends still hold.**

### 2.8 Open questions

1. **Is the solid calibrated without pores, or with them?** Without them, one
   material stands for AAC at one density. With them, the solid is calibrated so
   that the specimen *with* its pores matches, and other densities could follow.
   Suggested: without them first. With them, strength still falls too fast.
2. **Is this the product to match?** Suggested: yes. We know of no other AAC
   with strength, stiffness and bending all published.
3. **Is the 100 mm cube worth 50 h?** Suggested: yes, but last. If it comes out
   about 5% weaker, as the curve in §1.3 says, the size can be corrected for.
4. **Are three materials worth it?** Suggested: yes. They're what makes stage 3
   say something about compression, and not only about bending.
5. **Do we ask the Parma authors for their numbers?** Suggested: yes. It's the
   project lead's to do.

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
| Specimens whose sides are cut from a block grown at their height: square and round first, YADE's other shapes later | §1.3 | agreed on 2026-12-31, not planned yet |
| A packing recipe that works with finer spheres | §1.3 | tried on 2026-12-23, not settled |
| Strain measured inside the specimen, over its middle half | §1.3 | agreed on 2026-12-31. The stiffness from it joins the regression reference, if the three results there come out the same to the byte. Otherwise the work stops. It needs a decision record |
| Pores in a specimen, with the bonds across them cut | §1.5 | tried on 2026-12-23, in throwaway scripts |
| Measures of the breaking and of the stress inside: bonds broken, where, and how unevenly stress is spread | §1.2 | not discussed yet |
| JCFpm, a second contact law | §1.5 | only if the pores call for it. It needs a decision record, since the interface's specification leaves other laws out of version 1 |
| Calibration by rule: the correction, its rounds, the ductility that follows, and the verdicts | §2.4 | specified for the app (APP-16 to APP-19), not built |
| Lab numbers kept with their source, and shown beside the simulated ones | §2.2 | forge has no format for them yet |
| The range of stress that stiffness is taken over, as a setting | §2.3 | not discussed yet |
| Bending, as a plugin | §3 | planned (decisions 0029 and 0034) |
| Heat: conduction and expansion | §4 | not discussed yet. YADE has an engine for it, which our arm64 image was built without |

**Note: a trial to run before stage 1.** The project lead put it off on
2026-12-31. It looks for one packing recipe that works at every sphere size.
Today a packing is accepted once the forces inside it balance to 0.001. With 3
mm spheres, they were still at 0.005 to 0.009 after 42,000 steps. If packings
that are less at rest give the same strength, the limit can be relaxed for every
size. All would have a solid fraction of 0.62:

| Spheres | Limits to try | What it tells us |
|---|---|---|
| 5 mm | 0.05, 0.01 and 0.001, on five packings each | whether a looser limit changes the strength |
| 3 mm | 0.05 and 0.01, on five packings each | whether the same holds with finer spheres |
| 2 mm | 0.01, on three packings, not crushed | whether they get there at all |

It would take under an hour of computing, by estimate, crushed ten times faster
than M1's test and in a temporary data store. Five packings can show a large
effect, but not prove that there's none, so the *packing* study in §1.3 confirms
the limit.
