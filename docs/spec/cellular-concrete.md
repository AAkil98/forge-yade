# Cellular concrete — Studies specification

- **Status:** skeleton. Each section is written once its questions are settled
  with the project lead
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

_TBD_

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

| Change | For | Where it stands |
|---|---|---|
| Specimens of other shapes than a box, such as a cylinder | §1 | not discussed yet |
| Pores in a specimen | §1 | not discussed yet. In trials, some bonds reached across a pore, so any method has to cut those |
| The strain measured inside the specimen | §2 | proposed on 2026-12-26, with two questions open |
| Bending, as a plugin | §3 | planned (decisions 0029 and 0034) |
| Heat: conduction and expansion | §4 | not discussed yet. YADE has an engine for it, which our arm64 image was built without |

_TBD_
