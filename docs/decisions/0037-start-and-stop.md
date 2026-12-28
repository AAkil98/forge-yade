# 0037. The window starts studies, says how long they take, and stops them

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-28
- **Changes:** `forge plan --json`, which gains a schema, `schemas/plan.py`, a
  version and the expected times; `docs/interfaces/commands.md`, which gains it, and
  whose two formats are no longer drafts. The graphical interface's specification,
  §4.1: the state of `forge plan`. The project spec's §6.4 will follow at its
  update, which is on hold (decision 0029)

## Context

This is the last step of decision 0035's order: watching, the commands, then
*Start* and *Stop*. With it, someone can go from a study to its simulations
without a terminal, on a Mac or on Linux.

Before anything that takes over a minute, the app must say how long it should take
(APP-14). It computes nothing itself (APP-1), so forge has to say it. IDs change
with forge's code, so the app couldn't tell which old runs belong to a study anyway.

## Decision

1. **The time comes from the same study's finished simulations,** on a computer with
   the same CPU, as the project lead chose on 2026-12-28. Runs made with other code
   count: they're stale, but they took as long. The study's own file is used if there
   are none, and the window then says that it's a rough guess.
2. **`forge plan --json` gives it,** as the mean for each packing and run. The app only
   adds the times up, for as many at once as the user chooses.
3. **A dialog says it before the start,** with what's done already and the very command
   that will run (APP-1). What failed or is stale is run again only if the user ticks
   it.
4. **Two cores are left free** unless the user chooses otherwise (APP-32).
5. **While it runs,** a list has each specimen, and a bar says what's done and what's
   left, in time and never as a percentage. The first specimen that starts is
   shown, and any other can be chosen.
6. **forge runs in a session of its own and prints into files,** not into a pipe. So it
   goes on when the app closes or crashes (APP-31).
7. ***Stop* sends SIGTERM,** once forge has said `planned`. forge listens for it from
   then on, which it didn't quite: there was a moment between the two.
8. **Closing the window during a study asks:** let it finish, stop it, or stay
   (APP-12).
9. **If forge's command dies too soon,** the window says why, and calls what was running
   *not known*. It may well go on in its container.

## What it was based on

Tried on 2026-12-28, on the Mac, with the real window, the real forge and
`m1-regression` cut down to a few runs, in temporary data stores, the first three at
once:

- **A study with two packings to make and two runs** was started and watched to its
  end. The window expected less than a minute, and it took 59 s. The two runs took
  33 and 36 s, where the three before them took 20 to 21: more was running at once.
- **One was stopped while it ran.** 0.3 s later both runs showed as stopped. No claim
  and no container was left.
- **The app was killed while two runs went on.** Both completed.
- **A study was started in the window while another forge was running it.** Its two
  specimens showed as *run by another forge*, and could be watched all the same.

The first trial also showed a dialog that cut off its text, which the tests had
missed. One of them now checks that every text has room.

## Alternatives considered

- **The time from the study's file only:** always there. But it's written once by hand,
  for one computer.
- **From any study's simulations of the same size and speed:** there would be an answer
  more often. But forge would have to know what makes a test longer, and that differs
  from one kind of test to the next.
- **The app reads the old runs itself:** no change to forge. But it would have to know
  which old runs match, which is forge's own logic (APP-1).
- **SIGINT, exactly as Ctrl-C:** a program started in the background may ignore it.
  forge treats the two alike.
- **A pipe for the events:** the usual way. But forge's command would die with the app,
  and *Stop* goes through that command.

## Consequences

- **`forge plan --json` changes for whoever reads it:** it has a `format`, and the
  times. Nothing in the repo read it before.
- **No run becomes stale:** the simulation's code didn't change.
- **The expected time is a mean, for simulations that ran as they did then.** Ten at once
  are slower than two. When one takes longer than expected, the window says so.
- **Not there yet:**
  - A window that's opened again doesn't pick up a study that still runs. Its
    simulations can be opened one by one. Or the study can be started again: that
    skips those that are done, and shows those that run, as in the last trial
    (APP-12, APP-31).
  - Nothing compares the memory that a study needs with what Docker has. Ten at once
    need 5 GB for M1's studies, but 20 GB for `benchmark`, and Docker has 8 GB on the
    Mac used here. Fewer at once can be chosen.
  - Windows (decision 0034): the app says there that it can't start studies yet.
  - A project folder of the user's own (APP-34). Until then the studies are those in
    the repo.
