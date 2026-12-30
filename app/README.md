# The app

forge's graphical interface, a desktop app. Its specification is
[`docs/spec/graphical-interface.md`](../docs/spec/graphical-interface.md), and
it's being built step by step (decisions 0029 and 0034 to 0039).

**What it does today:** it starts a study, says how long that should take, and
shows its specimens being loaded and breaking, each beside its curve. It can stop
the study, or leave it to finish without the window. Then it shows the study's
results: every curve, and each variation's mean and scatter. It also opens any
simulation that forge has made. On Windows that's all it does, for now.

## Setting it up

It runs outside forge's containers, since a window needs the computer's own
screen. Its packages stay in `app/.venv`: nothing is installed for the whole
computer. With Python 3.12, from the top of the repo:

```sh
python3.12 -m venv app/.venv
app/.venv/bin/python -m pip install --require-hashes --only-binary :all: \
    -r app/requirements-dev.lock
```

That takes about 1 GB. It has been used on a Mac so far.

## Using it

```sh
cd app
.venv/bin/python -m forge_app                       # then File > Start, or Open
.venv/bin/python -m forge_app <a simulation's folder>
```

**To start a study,** forge has to work on this computer: Docker running, and
`forge.local.env` set up (the top of the repo's README). The studies are those in
`studies/`, and their simulations go into the data store that `forge.local.env`
names. The dialog says what's done already, how long the rest should take, and the
command that does the same in a terminal.

- The time comes from the same study's simulations that finished on this computer.
  Without any, it's a rough guess from the study's file.
- Two of the computer's cores are left free unless you choose otherwise. **Mind the
  memory:** the dialog doesn't. A study's file says what one simulation needs
  (`memory_per_run`), and all those at once must fit in what Docker has.
- What failed, or was made by an earlier version of forge, is run again only if you
  tick it.

**While it runs,** the list on the left has each specimen. The window shows the first
that starts, at its newest snapshot. Go back to an earlier one and it stays there,
while the curve goes on growing; End returns to the newest.

**If you close the window,** it asks whether to stop the study or let it finish. A
window that's opened later doesn't pick the study up again yet, but it can open each
of its simulations.

**To see a study's results,** click *Show the results* once it has ended, or choose
*File > Open a study's results* for one that finished earlier. This needs Docker
running too.

- Each curve is a specimen, in the colour of its variation. Point at one to see whose
  it is, and click it to open the specimen.
- The table has each variation's mean ± standard deviation. Choose a row to bring its
  curves to the front, and open it to see its specimens.
- The page says what isn't in the results: specimens that failed, weren't run yet, or
  were made by an earlier version of forge. *Start the study* runs them.

**To open a simulation,** choose its folder, one of those in the data store's `runs/`.
It needs snapshots, which forge has saved since 2026-12-26. One that still runs is
followed too.

| To | Mouse | Key |
|---|---|---|
| start a study | *File* | ⌘ N |
| watch another of its specimens | the list | ⌘ ↓ ⌘ ↑ |
| stop it, or show its command | the buttons below | ⌘ . and ⌘ K |
| see its results, or go back to them | the buttons | ⌘ R |
| open another study's results | *File* | ⇧ ⌘ O |
| open the specimen chosen in the results | click its curve, or double-click its row | ⌘ ↩ |
| show every curve alike again | *Study* | ⌘ 0 |
| play or pause | the button | Space |
| go to another snapshot | the slider, or a click on the curve | ← → Home End |
| turn it | drag | Shift with an arrow |
| move it | drag with Shift, or with the right button | |
| zoom, or go back to the first view | the wheel, or a double click | + − F |
| show the spheres, or the bonds | *Show* | S B |
| colour by damage, or by a stress | *Colour by* | D, Alt+1 to Alt+6 |
| draw movements 5 or 20 times larger | *Movement* | 1 2 3 |
| cut it open, and move the cut | *Cut open*, and its slider | C [ ] |

## Its code

| File | What it does |
|---|---|
| `commands.py` | starts forge's commands, and stops them |
| `progress.py` | reads their answers: what's planned, done and left |
| `runs.py`, `snapshots.py` | read forge's files. Nothing else does |
| `results.py` | reads a study's results, with each curve |
| `start.py` | the dialog that starts a study |
| `specimen.py`, `curve.py`, `scale.py` | draw the specimen, the curve and the colour scale |
| `results_page.py`, `curves.py` | the page with a study's results, and its picture of every curve |
| `window.py` | puts them together, with the menus |
| `units.py`, `colours.py`, `arrays.py`, `errors.py` | what the others share |

It imports none of forge's code, and names no material and no kind of test: a
test's `test.toml` says what to show (APP-29, APP-8). `tests/repo/test_app.py`
checks both, in forge's quick tier.

## Its tests

`tools/app-tests.sh` checks the types, for Linux, a Mac and Windows, and runs the
tests in `app/tests/`, which open real windows for a few seconds. The commit hook
runs it for a commit that touches `app/`. The tests have only run on a Mac since
2026-12-30, when the project stopped using CI (decision 0040). The tests read the examples that forge's own tests check, in
`tests/examples/`: a run, plans, events and results. No test starts the real forge:
`stand_in.py` takes its place, and prints those examples.

To change a package: edit `requirements.in` or `requirements-dev.in`, then in
`app/`, with [uv](https://docs.astral.sh/uv/):

```sh
for name in requirements requirements-dev; do
  uv pip compile --universal --python-version 3.12 --generate-hashes \
      --no-header $name.in -o $name.lock
done
```
