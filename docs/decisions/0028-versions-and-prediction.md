# 0028. Version numbers, and prediction left to version 2

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** decision 0001's list of tags, which gains one; the graphical
  interface's specification, above all APP-10 and APP-17. Nothing in the project
  spec yet: the edits it needs wait in section 6 of the interface's

## Context

The graphical interface's specification promises that every result names the
app's version (APP-23), and that every released version stays available
(APP-27). But nothing says how versions are numbered, and the code has no
version number: until now, a commit was enough to name it. Decision 0001 has
tags for the spec and for papers only.

The same specification put machine learning second, but still within M2. The
project lead decided on 2026-12-26 to leave it to version 2, along with what
builds on it, and that the graphical interface is to be complete by the end of
M2.

## Decision

1. **Version 1 simulates. Version 2 also predicts.** *Prediction* covers
   whatever gives an answer without simulating it first: machine learning from
   a project's simulations, design briefs (G6's second part), and learning from
   lab results directly.
2. **M2 delivers version 1.** It isn't done until the graphical interface is, as
   its specification describes it for version 1. Prediction gets a milestone and
   a specification of its own, later.
3. **The app and forge share one version number,** since they live in one repo
   and ship together:

   | Version | What it is |
   |---|---|
   | `0.x` | test versions, for trials |
   | `1.0.0` | the first public release, once it has passed the success test |
   | `1.1.0`, `1.2.0` | new features, such as users' own scripts |
   | `1.0.1`, `1.0.2` | fixes only |
   | `2.0.0` | prediction |

4. **A release is a tag on `main`,** `v` and the number, such as `v1.0.0`. Once
   published, it's never changed or moved: a mistake is mended by a new version.
5. **Release notes say whether the simulation code changed.** If it did, results
   that users already have are marked as made with an earlier version, and they
   should know before they update.
6. **Other numbers stay apart.** `spec-v2` is the second baseline of the project
   spec, and has nothing to do with version 2 of the app. File formats keep
   their own versions (decision 0008), and papers their own tags (PAPER-9).

## Alternatives considered

- **Machine learning in M2, after the app's first version:** the plan until now.
  It would make M2 longer, for something that calibration by rule and by hand
  can do without.
- **Calling it "postprocessing":** to people who use DEM, that means curves,
  figures and ParaView, which version 1 has.
- **A number each for the app and for forge:** they could then change
  separately. But a user gets both in one file, and would have to report two.
- **Versions named by date,** such as `2027.1`: simple, but they don't say
  whether an update only fixes things or adds to them.

## Consequences

- **Nothing is lost by waiting.** Runs already record their inputs and results,
  so version 2 can learn from projects made with version 1.
- **Version 1 has one way fewer to calibrate.** Where CPM's rule doesn't hold,
  as may be the case in bending, only calibration by hand is left.
- **M2's end depends on people outside the project:** someone to take the
  success test, and whoever signs the installers for Windows and the Mac.
- **"Predict" has two uses.** A calibrated material is *trusted* once its
  simulations predict a lab number that it wasn't fitted to. That's version 1,
  and involves no machine learning.
- This record doesn't allow anything to be built. Decision 0023 still rules
  that out before M4, until the project spec is updated.
- Where the version number is written is settled with the first test version.
