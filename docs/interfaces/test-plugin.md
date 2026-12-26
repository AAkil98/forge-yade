# Test-plugin contract: what makes a kind of test

- **Between:** whoever writes a test → `config/`, `sim/`, `analysis/`,
  `exhibits/` and the app, which use it
- **Requirements:** APP-8, APP-9, APP-36, APP-37, APP-38, ARCH-1, ARCH-3,
  ARCH-10, ARCH-11, CAL-2, EXP-2, EXP-6, EXP-7, EXP-11, REPRO-4
- **Made by:** decisions 0031, 0032 and 0033
- **Version:** `test.toml` names it: `format = "test-plugin/1"`. Readers refuse
  versions they don't know (ARCH-11). Version 1 is a draft until the bending
  plugin has used it: until then it may change without a new version
- **Schema:** `src/forge_yade/schemas/plugins.py`, with examples in
  `tests/examples/test-plugins/1/`

A test plugin is a folder that says what a kind of test is, how YADE carries it
out, and how its curve becomes numbers. forge's own tests and a user's follow
this contract alike, and the same code reads both (APP-9). Nothing else in forge
or the app names a kind of test (APP-8).

## 1. The folder

```text
uniaxial-compression/
├── test.toml     # what the test is (§2)
├── loading.py    # how YADE carries it out (§3)
└── results.py    # how the curve becomes numbers, and which settings clash (§4)
```

- **The folder's name is the test's name in files:** lowercase letters, digits
  and dashes. Studies and runs say `loading = "uniaxial-compression"`.
- **Where forge looks:** first in `catalog/tests/` of the folder that holds the
  studies, then in its own `catalog/tests/`. So a project's plugin takes the
  place of forge's own of the same name (decision 0032).
- All three files are needed. forge ignores any other file, and the two scripts
  can't import one, or each other (§5).

## 2. `test.toml`

It describes the test completely, so forge and the app never run a script to
know what a test is (APP-36). Forms, plots, tables and the data dictionary are
all made from it. Values are in SI units.

| Key | What it holds |
|---|---|
| `format` | `"test-plugin/1"` |
| `name`, `meaning` | the test's name for people, and what it does to the specimen |
| `specimen` | the shape of the specimens it takes: `"box"`, which covers cubes and prisms |
| `[settings.<name>]` | a setting: `label`, `meaning`, `unit`, `default`, and optionally `shown_in`, `whole` and limits |
| `[settings.<group>]` | settings that belong together: `label`, `meaning`, and `[settings.<group>.settings.<name>]` for each |
| `[measures.<name>]` | what's recorded during the test: `label`, `meaning`, `unit`, and optionally `shown_in` |
| `[curve.x]`, `[curve.y]` | the axes of its curve: `measure`, and optionally `label` and `flipped` |
| `[results.<name>]` | a number computed from the curve: the same keys as a measure |

For example, one setting of each kind:

```toml
[settings.strain_rate]
label = "Strain rate"
meaning = "How fast the platens move together: negative, since the specimen shortens."
unit = "1/s"
default = -0.1
below = 0

[settings.platens]
label = "Platens"
meaning = "The two rigid plates that load the specimen, and how they touch it."

[settings.platens.settings.young]
label = "Stiffness"
meaning = "Young's modulus of the platens' contacts (YADE: `FrictMat.young`)."
unit = "Pa"
shown_in = "GPa"
default = 2.0e11
above = 0
```

- **Limits:** `min` and `max` are values that the setting can take; `above` and
  `below` are values that it can't reach.
- **Every setting has a default.** What a study leaves out takes it, and it's
  recorded with the run like any other value (ARCH-3).
- **`max_steps` is a setting of every test:** its step limit, a whole number
  above 0 (EXP-11).
- **`shown_in`** changes only what people see. The schema lists the units that
  can be used.
- **Names that forge uses itself** are refused: `loading` for a setting, `step`
  and `time` for a measure, and `run_id`, `variation` and `replicate` for a
  result.

## 3. `loading.py`

It runs inside YADE, and has one function that forge calls:

```python
def load(omega, settings, run):
    """Load the specimen until the test is over, then return."""
```

forge gives the arguments of every function in this contract by position, so the
script can name them as it likes.

| Argument | What it is |
|---|---|
| `omega` | YADE's scene. The specimen is built, bonded and at rest |
| `settings` | every setting's value, by name. A group is a dictionary in it: `settings["platens"]["young"]` |
| `run` | what the test reports to, below |

- **`run.advance(steps)`** makes YADE run that many steps. If they would pass
  `max_steps`, the run fails as `step-limit` before any of them (EXP-11). It
  also saves the snapshots of the specimen (decision 0033), so a plugin does
  nothing for them, whatever steps it asks for.
- **`run.record(axial_strain=..., axial_stress=...)`** writes a row of
  `series.csv`: the step, the simulated time, then the measures in `test.toml`'s
  order. Each measure is given once, by its name. A value that isn't finite
  fails the run as `non-finite`.
- **To give up,** raise an exception that says why: the run fails as `error`.

What the script has to respect:

- YADE's steps run only through `run.advance`. That's how forge enforces the
  step limit, and saves snapshots of the specimen for every test alike.
- It records a row before it loads anything, so the curve starts at the start.
- Nothing depends on the clock or on unseeded randomness (REPRO-4). In YADE,
  that means `iterPeriod`, never `realPeriod`.
- It writes no file, and leaves the time step, the damping and the number of
  threads alone: those are the study's `numerics`.

## 4. `results.py`

It runs without YADE, and MUST NOT import it (ARCH-1, APP-37). Two functions:

```python
def results(curve, settings, specimen):
    """Return each result by name, computed from a curve."""


def problems(settings):
    """Return what's wrong between settings, one sentence each; none if fine."""
```

- **`curve`** holds the measures, and only them: a list of values for each name.
  A lab's curve goes through the same function (CAL-2), and has no steps.
- **`specimen`** is the packing recipe's `shape`: its `kind` and its
  `dimensions`, in metres. Bending needs the prism's width and height to turn a
  force into a stress.
- **`results`** returns every result that `test.toml` names, and no other. If
  the curve can't give one, it raises a `ValueError` that says why.
- **`problems`** is for what `test.toml` can't say, since its limits are for one
  setting at a time: "the test would reach stop_strain before seating_strain".
  forge calls it with every setting's value, each already within its limits,
  whenever it checks or plans a study. It can be left out if there's nothing to
  check.

## 5. Where the scripts run, and what counts in a run's ID

- **Both scripts run only in the sealed engine** (APP-37), since either may come
  from someone else.
- **What they may import,** which forge checks from the source before it runs
  them:

  | Script | May import |
  |---|---|
  | `loading.py` | Python's standard library, NumPy, YADE, and `forge_yade.sim.scene` |
  | `results.py` | Python's standard library and NumPy |

  An import under `if TYPE_CHECKING:` can be of anything, since it never runs.
  The check finds mistakes. It doesn't contain a script that wants to get around
  it (§8).
- **YADE is given the path of `loading.py` and the measures' names,** and
  nothing else of the plugin (decision 0032).
- **A run's fingerprint covers `loading.py`, and the measures' names in their
  order** (EXP-6), because both change what's in `series.csv`. Anything else in
  `test.toml` can change without making a run stale. A setting's value is in the
  run's inputs, so a new default changes only the studies that use it.
- **A change to `results.py`** never makes a run stale. The results are computed
  again (DATA-7).
- **An exhibit depends on `test.toml` and `results.py`** of the tests that it
  shows: its labels and units come from one, its numbers from the other
  (PAPER-8).

## 6. How settings are written in studies and runs

The `protocol` table of a run's `inputs.json` holds `loading`, which names the
kind of test, and every setting by its name. A group is a table of its own. The
entries of `catalog/protocols/` are written the same way, and a study's paths
follow: `protocol.strain_rate`, `protocol.platens.young`.

**M1's runs are already written like this,** so they stay readable, with the
same IDs and the same format version, `run-directory/1`. A stored run may lack a
setting that its test has gained since, as those from before decision 0016 lack
`seating_strain`. Readers accept that. A run that's being planned has them all.

## 7. How it's tested

- **Unit tests** (quick tier):
  - `tests/unit/test_plugins.py`: a `test.toml` that isn't right is refused,
    with a message that says why. Compression's keeps the limits, defaults and
    columns that M1's runs had;
  - `tests/unit/test_plugin_folders.py`: forge's own and one from another folder
    load through the same code; a plugin whose scripts fail as soon as they run
    can still be described; an import that isn't allowed is refused; no Python
    file of forge's names a kind of test;
  - `tests/unit/test_loading.py`: `run.advance` and `run.record`, without YADE;
  - `tests/unit/test_fingerprint.py`: what a change to each file makes stale;
  - `tests/unit/test_metrics.py`: compression's results.
- **Simulation tests:** `run.advance` and `run.record`, the step limit, and each
  of forge's own plugins.
- **Regression:** M1's ten runs, made again with the plugin, give the same
  `series.csv` to the byte (APP-38).

## 8. To settle

1. **Whether version 1 is enough for bending.** The format holds a sketch of it
   (`tests/examples/test-plugins/1/three-point-bending/`), but no bending test
   has run.
2. **How to contain a plugin from a stranger.** The engine has no network, but a
   script that runs in it can write wherever forge can: in the project folder
   and in the data store. That has to be closed before users can bring scripts,
   in 1.1. A first idea is to give each run its own folder and nothing else.
3. **How to keep the plugin that a run was made with.** A run records its
   fingerprint, which shows that a plugin has changed but can't bring the old
   one back. For forge's own, the commit that the run records can. A user's
   isn't in forge's git (REPRO-7), so this too is for 1.1.
