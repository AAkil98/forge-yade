# Commands contract: what forge answers in JSON

- **Between:** the `forge` commands → the app, and any other program that starts
  them (§5.5)
- **Requirements:** APP-29, APP-30, APP-31, ARCH-10, ARCH-11, EXP-9, EXP-11
- **Made by:** decisions 0036 to 0038, and 0041
- **Version:** each kind of answer has its own, in its `format` key:
  `run-events/1`, `plan/1` and `study-results/1`. Readers refuse versions they don't
  know (ARCH-11)
- **Schemas:** `events.py`, `plan.py` and `study_results.py` in
  `src/forge_yade/schemas/`, with examples in `tests/examples/`, in `run-events/1/`,
  `plan/1/` and `study-results/1/`

The app and forge exchange nothing but commands and files (APP-29). This contract
says what a program may rely on when it starts a command and reads its answer. So
far it covers `forge run`, `forge plan` and `forge results`.

## 1. What holds for every command

- **`--json` asks for JSON.** The standard output then holds the answer, and
  nothing else.
- **Problems are said in words,** on the error output, with or without `--json`.
  They can also come from the `forge` script or from Docker, which know nothing
  of JSON.
- **The exit code** is 0 for success, 1 for a failure and 2 for a command that was
  typed wrong.
- **It must not run in a terminal of its own.** In one, Docker mixes the two
  outputs and changes the ends of the lines. Pipes and files are fine. The app
  uses files, since a pipe breaks when its reader ends.

## 2. `forge run <study> --json`

It prints **events**, each a JSON document on a line of its own, as soon as it
happens.

| `event` | When | What it holds |
|---|---|---|
| `planned` | once, first | `study`; `packings`, the IDs of those to make; `runs`, each with its `run_id`, `packing_id`, `variation` and `replicate` |
| `started` | YADE is about to start on a packing or run | `kind`, `packing` or `run`, and its `id` |
| `ended` | it has ended, or won't start | `kind`, `id`, `state` and, if it failed, `failure`: the `reason`, a `message` for people and the `step`, if it got that far |

- **`planned` lists what this command launches,** and no more. What's done
  already isn't in it, nor are the failed and stale runs that it leaves alone.
  Both lists may be empty.
- **From `started` on, the directory can be read:** `runs/<id>/` or
  `packings/<id>/` in the data store is claimed and has its inputs. How to follow
  it is in the run-directory contract, §1.2.
- **The states** are:

  | `state` | What it means |
  |---|---|
  | `complete` | it ended well |
  | `failed` | it stopped without its results |
  | `interrupted` | this command was stopped first, and nothing is recorded |
  | `waiting` | a run whose packing isn't complete, so it didn't start |
  | `done` | another forge completed it meanwhile |
  | `held` | another forge is at it |

- **Not everything that ends has started:** `waiting`, `done` and `held` never
  have, nor has what was still to come when the command was stopped.
- **Several go on at once** with `--jobs`, so their events are mixed. For any one
  of them, `started` comes before `ended`.
- **To stop it,** send SIGINT, as Ctrl-C does, or SIGTERM, from `planned` on.
  Before that, the container may not be there yet, or not listen, and the signal
  could be lost. Each packing or run
  under way ends as `interrupted`. If that happens while packings are made, the
  runs get no event.
- **The end is the end of the output,** with the exit code: 0 if all went well, 1
  while any of the study's packings or runs has failed, earlier ones included, or
  128 plus the signal's number if it was stopped.
- **If nobody reads the events any more,** the simulations go on (APP-31). What
  became of them is in their directories, which are the record. The events are
  only news.

## 3. `forge plan <study> --json`

It prints one JSON document: what the study needs, and how long that should take.
It launches nothing and writes nothing.

| Key | What it holds |
|---|---|
| `study` | the study's name |
| `core_time` | how long all its runs should take together, in s, as the study's file says |
| `packings` | each packing: its `packing_id`, `state`, `expected_time` and `inputs` |
| `runs` | each run: its `variation`, `variation_label`, `replicate`, `run_id`, `packing_id`, `state`, `expected_time` and `inputs` |

- **The states** are `new`, `done`, `failed`, and `stale`, which is made with other
  simulation code (EXP-7). `forge run` launches the new ones, and the others only
  with `--retry-failed` and `--rerun-stale`. A run that's under way is `new` here.
- **`variation`** is the variation's name, which stored results use, such as
  `material.eps_crack_onset=0.0003`. **`variation_label`** says the same to people:
  `Cracking strain 0.03 %`. It's for showing only: its words can change, and no two
  of a study's variations have the same one.
- **`expected_time`** is in s, for one at a time. It's the mean of how long the same
  ones took before, on a computer with this CPU, whatever code made them:

  | Of | The mean of |
  |---|---|
  | a run | its variation's finished runs, or else those of the whole study |
  | a packing | the study's finished packings |

  If there are none, the key is absent. `core_time` is all that's known then, and
  it's a guess.
- **`inputs`** are the packing's or run's `inputs.json`, in the run-directory
  contract's format.

## 4. `forge results <study> --json`

It prints one JSON document: the study's results, by variation, and which of its
runs aren't in them. It does what `forge results` does without `--json`: it computes
the results from the runs that are done and keeps them in the data store, unless
they're there already (decision 0013). No simulation starts.

| Key | What it holds |
|---|---|
| `study` | the study's name |
| `test` | its kind of test: the folder in `catalog/tests/` whose `test.toml` says what each result is, and in which unit |
| `results_id` | the results are in `results/<study>/<results-id>/` in the data store |
| `variations` | each variation, in the study's order: its `name`, `label`, `runs`, `mean` and `std` |

- **`name` and `label`** are the plan's `variation` and `variation_label` (§3).
- **`runs`** has every run of the variation, by replicate: its `replicate`, `run_id`,
  `state` and, if it's done, its `values`. The states are those of `forge plan`
  (§3). A run that's under way is `new` here too.
- **`values`, `mean` and `std`** hold a number for each result of the test, by name,
  in the unit that `test.toml` gives as `unit`. They're those of the results folder's
  tables, to the last digit.
- **`std`** is the sample standard deviation (n - 1).
- **What there isn't is absent,** never zero or empty: `mean` if none of the
  variation's runs is done, and `std` with fewer than two.
- **If none of the study's runs is done,** the answer has no `results_id`, nothing is
  written, and the exit code is 0. Without `--json` it's a failure, said in words.
- **Each run's curve** is in `runs/<run_id>/series.csv` in the data store, as the
  run-directory contract says.

## 5. How it's tested

- **Unit tests** (quick tier): the examples are events, plans and results, to the
  character, and what isn't one is refused (`tests/unit/test_events.py`,
  `tests/unit/test_plan_answer.py`, `tests/unit/test_results_answer.py`).
  `forge results --json` gives the same numbers as the results folder, and the state
  of each run that isn't in them (`tests/unit/test_cli.py`).
  `forge run --json` prints nothing else, tells
  each start and each end, says why a run failed, goes on without a reader, and can
  be stopped from its first event on (`tests/unit/test_cli.py`). A start is told
  once the directory can be read (`tests/unit/test_launch.py`). Where the expected
  times come from is in `tests/unit/test_plan.py`.
- **The app's tests** (`app/tests/test_start.py`, `app/tests/test_results.py`) put a
  stand-in in forge's place, which prints the same examples. One of them kills the
  app's side, and checks that the stand-in goes on (APP-31).
- **Still to come:** the same with real simulations, on each system (APP-31). It
  was done by hand on the Mac (decision 0037).
