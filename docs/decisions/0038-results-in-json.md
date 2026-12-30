# 0038. `forge results --json` gives a study's results

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-29
- **Changes:** `forge results`, which gains `--json`; its schema,
  `schemas/study_results.py`; `docs/interfaces/commands.md`, §4. The graphical
  interface's specification, §4.1: the state of `forge results`. The project spec's
  §6.4 will list the option at its update, which is on hold (decision 0029)

## Context

The window's third part shows a study's results: every specimen's curve, and each
variation's mean and scatter (decision 0034; the interface's spec, §2.2). The app
computes nothing itself (APP-1), and every command that it uses must answer in JSON
(APP-30). `forge results` wrote its tables and said in words where they are.

## Decision

1. **`forge results --json` does what `forge results` does,** and prints the results
   instead of its text. It computes them from the runs that are done and keeps them in
   the data store, unless they're there already (decision 0013). So what the app shows
   has an ID, and is what a paper can cite. Without the option nothing changes.
2. **The numbers are read back from the results folder,** through the reader that checks
   its files against their checksums. They're the same to the last digit.
3. **Every run of the study is in the answer, done or not,** with its state as in
   `forge plan`. So the app can say what was left out without a second command.
4. **What there isn't is absent:** the mean of a variation without a finished run, and
   the deviation with fewer than two. Never zero, and never `null`.
5. **That no run is done yet is an answer, not a failure.** The exit code is then 0, the
   answer has no `results_id`, and nothing is written. Without `--json` it's still a
   failure, since someone who types the command expects results.
6. **It names the kind of test.** What each result is called and its unit are in that
   test's `test.toml`, which the app reads already (decision 0034).
7. **Results from an earlier version of forge aren't in it** (the project lead,
   2026-12-29). Their runs are there, as `stale`. Showing them, marked *Made with an
   earlier version* (APP-23), is a unit of its own, after the results page.

## What it was based on

Tried on 2026-12-29, on the Mac, with `m1-regression` cut down to a few runs, in a
temporary data store. The three answers are the example files:

- **Three variations of four specimens,** all done.
- **One with some left out:** a step limit that one of two specimens passed and the
  other didn't, and a variation that had never run.
- **The first again, after a change to the simulation's code:** every run is `stale`.

With twelve runs the command takes 1.6 s the first time and 1.5 s from then on.
Most of that isn't the results, since finding them already there saves so little.

Twelve faults were put into the code on purpose. The tests caught eleven. The one that
they missed, `null` for what's absent, they catch now.

## Alternatives considered

- **The app reads the results folder itself:** no change to forge. But it would have to
  find which of a study's folders is the current one, and that takes the plan and the
  fingerprints, which are forge's own logic (APP-1).
- **An answer that writes nothing,** as `forge compare` computes its own side: looking
  would leave no trace. But the window would show numbers without an ID, and a paper
  would cite others, even if they're equal.
- **A failure when no run is done,** as without `--json`: the same exit code for both.
  But the app couldn't tell it from a real problem except by reading the words.
- **The curves in the answer too:** one source for the whole page. But they're in the run
  directories, which the app reads already, and a study of 312 runs has over half a
  million rows.
- **Labels and units in the answer:** easier for other programs. But the app would then
  have them from two places. `forge list` will give them (the interface's spec, §4.1).

## Consequences

- **Nothing becomes stale:** neither the simulation's code nor the analysis's changed. In
  the trial, the runs and the results kept their IDs.
- **Results of uncommitted code still block a paper** (decision 0018): they
  keep the same ID once it's committed. That now also holds for someone who opens the
  results page while they change the analysis code.
- **Each look at a study that goes on can leave a folder** in the data store, since more
  runs give other results. They're two small tables and a record.
- The results page can be built next.
