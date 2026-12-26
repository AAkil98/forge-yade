# 0032. Compression is a plugin, and how forge finds and runs one

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-26
- **Changes:** the test-plugin contract (0031), on what it left open; decision
  0012, on the arguments that YADE's entry takes; decision 0016, on protocols
  that don't set `seating_strain`. The project spec's own edits wait in section
  6 of the graphical interface's specification (decision 0029)

## Context

Decision 0031 says what a test plugin holds. Moving compression into one raised
questions that it doesn't answer: where forge looks for a plugin, how YADE gets
it, and what else of forge depends on it.

## Decision

1. **forge looks in the project first, then among its own.** The project is the
   folder that holds the studies, and its plugins are in its `catalog/tests/`,
   where forge's own are in its repo. So a project can keep the version of a
   test that its runs were made with, whatever forge ships later.
2. **YADE is given the path of `loading.py` and the measures' names,** as two
   more arguments of a run. The simulation code never reads `test.toml`, so
   nothing else in it can change a run, or make one stale.
3. **A run's inputs hold any test's settings.** Their schema knows that
   `protocol` names a kind of test, and has settings with names and values. The
   plugin checks them when a study is planned. Stored runs are read without
   their plugin, as they were written.
4. **A setting that a protocol leaves out takes its default,** as the contract
   says, and is written in the run's inputs. Decision 0016 refused a protocol
   without `seating_strain`, because it had no default then. It has one now,
   -2e-3, the value that 0016 gave the catalog's protocol. The plugin's
   `problems` makes 0016's other check, that it comes before `stop_strain`. Runs
   from before 0016 can still be read, but the code that ran a test without that
   setting is gone.
5. **An exhibit depends on `test.toml` and `results.py`** of the tests that it
   shows, besides what it depended on already: its labels and units come from
   one, and its numbers from the other. So `forge paper check` finds the
   exhibits that either has changed.
6. **`forge compare` refuses two sets that don't have the same results,** since
   tests can now differ in what they compute.
7. **Imports for type checkers only are allowed** in both scripts, under
   `if TYPE_CHECKING:`, because they never run.

## Alternatives considered

- **The simulation code reads `test.toml` itself:** one argument fewer. But the
  schema of `test.toml` would then count in every run's fingerprint, and a new
  key for the app's sake would make every stored run stale.
- **forge's own plugins first:** a project couldn't then shadow one by
  accident. But an update of forge could make a project's runs stale with no way
  back.
- **A copy of the plugin in each run's folder:** a run would hold all that made
  it. It isn't needed for forge's own, whose commit each run records. For a
  user's it may be: see below.

## Consequences

- **Every stored run is stale,** and so are the demo's exhibits. Decision 0029
  plans to make its ten runs again once, after the snapshots.
- **The curves are the same to the byte** (APP-38). On 2026-12-26, on the Mac,
  the ten packings and ten runs of `m1-cube-compression` were made again with
  the plugin, into a temporary data store. All ten `packing.npz` and all ten
  `series.csv` have the checksums of the stored ones, and so has the
  `statistics.csv` computed from them.
- `sim/protocols/` and `analysis/metrics.py` are gone. No Python file of forge's
  names a kind of test, and a test checks that (APP-8).
- **The check of imports finds mistakes, and contains nothing.** A script that
  wants to get around it can. Containing a stranger's plugin is still to be
  solved before 1.1 (the contract's §8).
- **For 1.1, a run made with a user's plugin records only its fingerprint.**
  That shows that the plugin has changed, but can't bring the old one back
  (REPRO-7). It's added to the contract's §8.
