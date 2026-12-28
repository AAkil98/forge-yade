# 0036. `forge run --json` tells each start and each end as it happens

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-28
- **Changes:** a new contract, `docs/interfaces/commands.md`, with its schema
  `schemas/events.py`; `forge run`, which gains `--json`. The graphical
  interface's specification, §4.1: the state of `forge run`. The project spec's
  §6.4 will list the option at its update, which is on hold (decision 0029)

## Context

The app starts simulations with `forge run`, and has to show what's done and
what's left (APP-14). Every command that it uses must be able to answer in JSON,
in a form that `schemas/` defines (APP-30). `forge run` only said how each packing
and run ended, in words, and a start wasn't said at all.

This is the second step of decision 0035's order: watching, then the commands,
then *Start* and *Stop*.

## Decision

1. **`forge run --json` prints events,** one JSON document a line, instead of its
   text. Without the option nothing changes.
2. **There are three:** `planned`, first, with what will be launched; `started`,
   as YADE is about to start on a packing or run; and `ended`, with how it ended
   and, if it failed, why.
3. **Each line names the format's version,** `run-events/1`, so any line can be
   read alone. It's a draft until the app starts studies with it.
4. **Problems stay in words,** on the error output.
5. **The simulations go on if nobody reads the events any more** (APP-31). The run
   directories remain the record, and the events are only news.
6. **`forge list` waits** until a screen needs it. Until then the app reads
   `test.toml`, as decision 0034 has it.

## What it was based on

Tried on 2026-12-28, on the Mac, with `m1-regression` cut down to a few runs, in
temporary data stores:

- **A study with a packing to make and four runs, two of which reach their step
  limit on purpose:** 11 events, in order, and exit code 1. They're now an example
  file, and so are those of the next one.
- **A study stopped after 3 seconds:** both of its runs came out as `interrupted`,
  one of which had never started. The exit code was 143, for SIGTERM.
- **A reader that left after the first line:** Docker's own command stopped at
  once, with "broken pipe", but forge went on in its container and completed both
  runs.

In that last case Docker shields forge from the closed pipe. An engine that
isn't in a container may not, so forge also handles it by itself, which a unit
test checks.

## Alternatives considered

- **One JSON document at the end,** like `forge plan --json`: simpler to read. But
  a study can take hours, and the app has to show it meanwhile.
- **No events: the app looks at the run directories only,** as it does to follow a
  run. It has to do that anyway after it was closed. But it would have to list
  every directory again and again, and a run that waits or is held leaves nothing
  there.
- **A last event with the totals:** the exit code and the events before it say as
  much, and a reader has to cope with an output that's cut short in any case.
- **Times in the events:** the run directories have them, and a reader knows when
  a line arrived. They can be added when a screen needs them.
- **`forge list` in the same unit,** as decision 0034 planned: nothing uses it yet.

## Consequences

- **No run becomes stale:** the simulation's code didn't change. The runs of the
  trials kept the IDs that they had before it.
- Whoever starts `forge run --json` on Docker sees Docker's own command fail if
  they stop reading, though the simulations go on. The app has to look at the
  directories then, not at the exit code.
- *Start* and *Stop* can be built next. They still need the time that a study
  should take (APP-14).
