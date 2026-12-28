# forge-yade

Reproducible numerical experiments on cellular concrete specimens with
[YADE](https://yade-dem.org) (Yet Another Dynamic Engine), an open-source
discrete element method (DEM) framework.

**Status:** milestone M1, one compression test from config files to a paper, is
built and meets its pass criteria. It closes once the specification is updated.
Read the specification first: [`docs/spec/project.md`](docs/spec/project.md).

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

This runs M1's compression test, ten times with different packings, then builds
the demo paper from the results:

```sh
./forge run m1-cube-compression --jobs 5
./forge paper build demo
```

The PDF is `papers/demo/build/manuscript.pdf`. `--jobs` sets how many
simulations run at once: each takes one core and up to 0.5 GB of memory.
`./forge --help` lists the other commands.

## The app

A desktop app is being built in [`app/`](app/README.md). Today it shows one
simulation: the specimen as it's loaded and breaks, beside its curve.

## License

Code is under the [MIT license](LICENSE). Data and exhibits are under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), unless a journal's
agreement requires otherwise.
