# The app

forge's graphical interface, a desktop app. Its specification is
[`docs/spec/graphical-interface.md`](../docs/spec/graphical-interface.md), and
it's being built step by step (decisions 0029, 0034 and 0035).

**What it does today:** it opens one simulation, and shows the specimen being
loaded and breaking, beside its curve. If the simulation is still running, the
window follows it. It can't start one yet.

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
.venv/bin/python -m forge_app                       # then File > Open
.venv/bin/python -m forge_app <a simulation's folder>
```

A simulation's folder is one of those in the data store's `runs/`. It needs
snapshots, which forge has saved since 2026-12-26.

**To watch one live,** start its study with `./forge run` in a terminal, then open
the newest folder in `runs/`. The window stays at the newest snapshot. Go back to
an earlier one and it stays there, while the curve goes on growing; End returns to
the newest.

| To | Mouse | Key |
|---|---|---|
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
| `runs.py`, `snapshots.py` | read forge's files. Nothing else does |
| `specimen.py`, `curve.py`, `scale.py` | draw the specimen, the curve and the colour scale |
| `window.py` | puts them together, with the menus |
| `units.py`, `colours.py`, `arrays.py`, `errors.py` | what the others share |

It imports none of forge's code, and names no material and no kind of test: a
test's `test.toml` says what to show (APP-29, APP-8). `tests/repo/test_app.py`
checks both, in forge's quick tier.

## Its tests

`tools/app-tests.sh` checks the types and runs the tests in `app/tests/`, which
open real windows for a few seconds. The commit hook runs it for a commit that
touches `app/`, and GitHub runs the same on Linux, a Mac and Windows. They read
the example run that forge's own tests check, in
`tests/examples/run-directory/1/`.

To change a package: edit `requirements.in` or `requirements-dev.in`, then in
`app/`, with [uv](https://docs.astral.sh/uv/):

```sh
for name in requirements requirements-dev; do
  uv pip compile --universal --python-version 3.12 --generate-hashes \
      --no-header $name.in -o $name.lock
done
```
