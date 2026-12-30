# 0041. Variations have labels, for people

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-30
- **Changes:** what `forge plan --json` and `forge results --json` answer, with a key
  more in each: `schemas/plan.py`, `schemas/study_results.py` and
  `docs/interfaces/commands.md`. A new file, `config/labels.py`. The app, which shows
  the labels. No name, ID or stored file changes

## Context

A variation's name comes from its values (EXP-3): `material.eps_crack_onset=0.0003`.
The window showed that name in the table of results, under the mouse and in the list
of simulations. It's exact, but it's written for a study's file. The app can't say it
better by itself: it names nothing of the catalog (APP-8) and has no logic of its own
(APP-1).

## Decision

1. **forge gives each variation a label beside its name,** such as
   `Cracking strain 0.03 %`: `label` in the results, and `variation_label` with each
   run of the plan. The app shows it as it is. In the table of results, the name is one
   hover away, for whoever edits the study's file.
2. **The name stays as it is.** Stored results use it, and `forge compare` matches two
   studies by it.
3. **A label lists what the variation sets, in the study's order,** with each value in
   the unit that people use. The variation that sets nothing is `Base`.
4. **A test's settings are called what its `test.toml` calls them,** after their group's
   label if they have one: `Platens: Stiffness 200 GPa`. A new test needs nothing else.
5. **Every other setting has its label in `config/labels.py`.** A test compares the list
   with the schemas: a setting without a label fails it, and so does a wrong unit.
6. **Numbers have the digits that the study gives them,** and at least four if the unit
   needs them: 0.675 rad is 38.67 deg.
7. **No two variations of a study have the same label.** Should two come out the same,
   all of that study's are their names.
8. **The answers' versions stay `plan/1` and `study-results/1`.** A reader that doesn't
   know the new key misreads nothing (ARCH-11).

## What it was based on

- **Where the labels can be.** A run's fingerprint covers `schemas/base.py`,
  `schemas/catalog.py` and `schemas/study.py`, since the simulation code imports them.
  Labels written there, beside each setting, would have made every stored run stale, and
  so would each later change of a word. It covers nothing in `config/`.
- **The examples.** The code that makes the labels added them to the six example files.
  forge itself then printed the three examples of results again, from the same runs, and
  they were identical. For the plan of a study that hasn't run, its runs and labels were
  the same.

## Alternatives considered

- **Labels in the app:** no change to forge. But a new material's settings would then
  need a new app (APP-8).
- **The parts of a label, for the app to put together:** more flexible, for a table with
  a column for each setting. Nothing needs it yet, and `forge list` will give the
  settings one by one.
- **Showing the base's values too,** `Cracking strain 0.02 %` instead of `Base`: easier
  to compare when a study varies one thing, longer when it varies several.
- **Better names instead of labels:** one thing less. But results that are stored
  already would no longer match their studies.

## Consequences

- A setting added to a schema needs a label, or the quick tier fails.
- A variation that sets many things has a long label. The table cuts it short in a
  narrow window, and shows all of it under the mouse.
- `forge list` can use the same labels when it exists (APP-30).
