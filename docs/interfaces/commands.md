# Commands contract: what forge answers in JSON

- **Between:** the `forge` commands → the app, and any other program that starts
  them (§5.5)
- **Requirements:** APP-29, APP-30, APP-31, ARCH-10, ARCH-11, EXP-9, EXP-11
- **Made by:** decision 0036
- **Version:** each kind of answer has its own, in its `format` key. Readers
  refuse versions they don't know (ARCH-11). `run-events/1` is a draft until the
  app starts studies with it: until then it may change without a new version
- **Schemas:** `src/forge_yade/schemas/events.py`, with examples in
  `tests/examples/run-events/1/`

The app and forge exchange nothing but commands and files (APP-29). This contract
says what a program may rely on when it starts a command and reads its answer. So
far it covers `forge run`. `forge plan --json` answers in JSON too, and joins when
the app first uses it.

## 1. What holds for every command

- **`--json` asks for JSON.** The standard output then holds the answer, and
  nothing else.
- **Problems are said in words,** on the error output, with or without `--json`.
  They can also come from the `forge` script or from Docker, which know nothing
  of JSON.
- **The exit code** is 0 for success, 1 for a failure and 2 for a command that was
  typed wrong.
- **It must not run in a terminal of its own.** In one, Docker mixes the two
  outputs and changes the ends of the lines. Pipes are fine.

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
- **To stop it,** send SIGINT, as Ctrl-C does, or SIGTERM. Each packing or run
  under way ends as `interrupted`. If that happens while packings are made, the
  runs get no event.
- **The end is the end of the output,** with the exit code: 0 if all went well, 1
  while any of the study's packings or runs has failed, earlier ones included, or
  128 plus the signal's number if it was stopped.
- **If nobody reads the events any more,** the simulations go on (APP-31). What
  became of them is in their directories, which are the record. The events are
  only news.

## 3. How it's tested

- **Unit tests** (quick tier): the examples are events, to the character, and
  what isn't one is refused (`tests/unit/test_events.py`). `forge run --json`
  prints nothing else, tells each start and each end, says why a run failed, and
  goes on without a reader (`tests/unit/test_cli.py`). A start is told once the
  directory can be read (`tests/unit/test_launch.py`).
- **Still to come:** the app killed while simulations run, on each system
  (APP-31).
