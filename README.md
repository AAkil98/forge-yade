# forge-yade

A virtual laboratory that crushes specimens of concrete on your own computer, and
keeps a record of how each result was made.

![The app's window: a cube made of spheres, most of them orange or dark red, beside a
curve of stress against strain that has just passed its peak](docs/pictures/specimen.png)

*A 50 mm cube of cellular concrete, just after its peak load. It's made of about 1,050
spheres, bonded together: the darker a sphere, the more its bonds have cracked.*

forge-yade runs numerical experiments with [YADE](https://yade-dem.org), an open-source
framework for the discrete element method (DEM), and turns them into results that others
can check:

- **A study is one text file.** It names a specimen, a test and what to vary. Each
  variation is run several times, on specimens packed differently, so every mean comes
  with its scatter.
- **Every result can be traced** to the code, the settings and the software that made
  it. The simulations run in a fixed container image, so another computer can run them
  again.
- **Papers cite recorded data.** One command rebuilds a paper's figures and numbers from
  the simulations.
- **It works from a terminal or a window.** The desktop app starts the same commands, and
  shows each specimen as it breaks.

![The app's results page: twelve curves in three colours, above a table with each
variation's strength, strain at the peak and stiffness](docs/pictures/results.png)

*A small trial study in the app, [`bond-strength`](studies/bond-strength/study.toml):
the bonds as they are, then cracking later, then less ductile. Each has four specimens.*

## Where it stands

**The material isn't calibrated yet, so don't use these numbers for real concrete.** Its
values come from published work, and haven't been fitted to lab tests. Its 50 mm cubes
reach about 7 MPa, where the lab's 100 mm cubes reached 3.94 MPa
([Michelini et al., 2022](https://doi.org/10.14311/APP.2022.33.0370)). Bending tests come
next, then calibration against lab data.

It's under construction, and there's no release yet:

- **Tests:** uniaxial compression. Each kind of test is a
  [plugin](docs/interfaces/test-plugin.md).
- **Materials:** one, an autoclaved aerated concrete of about 500 kg/m³. The code isn't
  tied to it.
- **Systems:** it's developed and tested on a Mac. On Linux, forge last passed its tests on
  2026-12-30, and nothing tests it there any more.

## Setting up a machine

Once per machine. You need `git` and Docker, on a Mac or Linux. YADE, Python
and LaTeX come in the project's container images, so don't install them.
Podman should work too, but hasn't been checked yet.

```sh
# 1. Get the code
git clone https://github.com/AAkil98/forge-yade.git
cd forge-yade

# 2. Turn on the hooks: no pushes to main, no commits while the tests fail
git config core.hooksPath tools/hooks

# 3. Choose a folder for the data store: packings, runs and results
mkdir -p ~/data/forge-yade
echo "FORGE_DATA_STORE=$HOME/data/forge-yade" > forge.local.env

# 4. Make the store
./forge store init
```

- **The data store** can be another folder, but not one inside a git repo or
  synced by iCloud, Dropbox or the like. The
  [data store contract](docs/interfaces/data-store.md) says why, in §5. It
  isn't backed up for you.
- **`forge.local.env`** holds this machine's settings and stays out of git. The
  [host contract](docs/interfaces/host.md) lists them all, in §1.
- **The images download the first time a command needs them,** without a login:
  about 0.7 GB for running studies, and 2.8 GB more for building papers.

## Trying it

This crushes ten cubes, each packed differently, then builds the demo paper from the
results:

```sh
./forge run m1-cube-compression --jobs 5
./forge paper build demo
```

The PDF is `papers/demo/build/manuscript.pdf`. `--jobs` sets how many
simulations run at once: each takes one core and up to 0.5 GB of memory. On the
Mac it was written on, a simulation takes about two and a half minutes.
`./forge --help` lists the other commands.

## The app

The desktop app is in [`app/`](app/README.md), whose README says how to set it up and use
it. It starts a study, says how long that should take, shows its specimens breaking
while it runs, then shows its results. It needs Python 3.12, and forge set up as above.
Start with `bond-strength`, the study in the pictures: it takes about ten minutes of
computing, shared between the simulations that run at once.

## How it's built

The [specification](docs/spec/project.md) says what forge-yade must do, and the
[decisions](docs/decisions) say why it's built this way. The first milestone, one test
from its text files to a paper, meets its criteria. The second is the app, which has a
[specification](docs/spec/graphical-interface.md) of its own.

## License

Code is under the [MIT license](LICENSE). Data and exhibits are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), unless a journal's
agreement requires otherwise.
