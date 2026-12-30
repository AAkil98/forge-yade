# Images

The container images forge runs in (§4 of the spec). Machines pull them by
the digests pinned in `images.lock` and never build their own (ENV-5). The
`images` workflow built and published them (QUAL-8). **It doesn't run any more:** the
project stopped using CI on 2026-12-30, and the next change to an image has to decide
first how it's built (decision 0040).

| Image | Definition | Holds |
|---|---|---|
| environment | `environment/Dockerfile` | Ubuntu 26.04, YADE and every dependency of runs and exhibit builds (ENV-1); no forge code (ENV-2) |
| dev | `dev/Dockerfile` | the environment image, plus the test and code-check tools (QUAL-4): pytest, Ruff, mypy, import-linter, ShellCheck, gitleaks, and VTK's Python package |
| TeX | none: upstream `texlive/texlive`, pinned by digest | TeX Live, for manuscripts (PAPER-7) |

## `images.lock`

The images forge uses, one line per image and architecture:
`<image> <arch> <repository>@sha256:<digest>`, where `<image>` is
`environment`, `dev` or `tex` and `<arch>` is `amd64` or `arm64` (the host
contract, `docs/interfaces/host.md` §2). The environment digest is the
environment ID (ENV-9).

Pins change only in a commit with a decision record (ENV-4, ENV-5), after
the `images` workflow has built the candidates and passed the environment
tier on both architectures. Its run summary gives the lines to paste. The
first pins are decision 0005's.

Found while pinning them (2026-12-18):

- **A rebuild gives new digests**, even from the same definition, unless
  every layer comes from cache. The Actions cache is per branch: a branch
  reads its own and `main`'s. So a new branch's first run, or one that
  starts before `main`'s run has saved its cache, builds from scratch and
  gets new digests. Pin the digests of the run that passed, never "the
  same image again".
- **One version can carry several `candidate-` tags.** When a cached build
  gives a digest that's already in the registry, GHCR adds the new tag to
  the existing version. The pruning rule ("every tag starts with
  `candidate-`") handles that; a pinned version stays pinned whatever its
  tags.

## What pins the environment

- **The base image**, by digest (`FROM ubuntu:26.04@sha256:…`).
- **Ubuntu packages**, from Ubuntu's snapshot archive at the moment in the
  `SNAPSHOT` build argument. Every apt command reads that one snapshot.
- **Other Python packages**, from `environment/requirements.lock`, with a
  hash for every file. They're installed in `/opt/forge/site`, which is on
  `PYTHONPATH`, so YADE's Python sees them too. The build fails if one of
  them shadows a package from Ubuntu (`check_no_overlap.py`).

Changing any of these changes the environment, and that takes a decision
record (ENV-4).

## Pitfalls

Found while writing the first environment (2026-12-17, Ubuntu 26.04, apt
3.2.1).

1. **The snapshot archive needs a bootstrap step.**
   - `APT::Snapshot` in `/etc/apt/apt.conf.d/` makes every apt command read
     `snapshot.ubuntu.com/ubuntu/<moment>/`. On 26.04 that serves both
     architectures: the arm64 base image's sources point at the main archive,
     not `ports.ubuntu.com`, and the snapshot's `ubuntu-ports/` paths answer
     401.
   - The snapshot server is slow: about 0.5 MB/s, measured on 2026-12-17.
     Installing YADE fetches several hundred MB, so a build without cached
     layers takes well over half an hour.
   - The service only answers over HTTPS: plain HTTP is redirected (301).
     The bare base image has no CA certificates, so the first `apt-get
     update` fails the TLS check, and the failure is only a warning. apt
     falls back to the indexes it already has, and the build goes on with
     the base image's packages, not the snapshot's.
   - Fix: install `ca-certificates` from the snapshot with
     `-o Acquire::https::Verify-Peer=false`, then update again with normal
     TLS. Skipping the peer check is safe because apt still checks every
     index against Ubuntu's signing key: TLS adds no integrity here, only
     privacy.
   - Check: `apt-cache policy <package>` lists `snapshot.ubuntu.com/…` as
     its only source.
2. **Python packages Ubuntu doesn't ship.**
   - Ubuntu 26.04 refuses `pip install` into the system Python (PEP 668).
   - A virtual environment with access to the system packages would work,
     but YADE starts the system `python3`, so the venv's packages would be
     missing inside YADE scripts.
   - Instead: install with `pip install --target /opt/forge/site
     --no-deps --require-hashes --only-binary=:all:`, and put that folder on
     `PYTHONPATH`.
   - `PYTHONPATH` comes before the system's packages, so a locked package
     that Ubuntu also installed would silently replace Ubuntu's version for
     YADE too. `check_no_overlap.py` fails the build if that happens.
   - The lock is generated with `--universal`, so it holds every platform's
     hashes, and one lock serves both architectures.
3. **A locked package can depend on one that Ubuntu installs.**
   - The first lock had pydantic 2.14.4, which needs `typing-extensions`
     4.16 or later. Ubuntu's snapshot installs 4.15.0 for YADE, so the lock
     pulled in 4.16.0, and the overlap check stopped the build.
   - Fix: `environment/ubuntu.txt` lists the versions Ubuntu installs, as
     constraints. The lock is resolved against them, and leaves those
     packages out (`--no-emit-package`), so Ubuntu's copies are used. That
     gave pydantic 2.13.5.
   - When `SNAPSHOT` changes, update `ubuntu.txt` from `apt-cache policy` in
     the new image, and regenerate the lock.

## The dev image

- **Base:** the environment image, passed as the `ENVIRONMENT` build
  argument: its digest reference in CI, a local tag on a Mac. The build
  context is `env/`, so the build reuses `environment/check_no_overlap.py`.
- **Python tools** live in a virtual environment at `/opt/forge/tools`,
  which sees the image's packages (QUAL-4). `dev/requirements.lock` is
  resolved against `dev/environment.txt`, which lists every Python package
  of the environment image, and leaves them all out. The build fails if a
  tool would replace one of them.
- **ShellCheck** comes from the environment's snapshot. **gitleaks** is the
  upstream release, checked against the SHA-256 that its release published:
  Ubuntu's is from 2023. Upstream publishes no build attestation, so the
  checksums only pin what was downloaded on 2026-12-18.
- **VTK's Python package** (`python3-vtk9`) is for the tests only: they read
  snapshots back with it (APP-26, decision 0033). It isn't in the environment
  image, because forge writes snapshots without VTK, and adding it there would
  change the environment ID. It comes from Ubuntu, not PyPI, since YADE has
  already loaded Ubuntu's VTK in the process that the tests run in. It depends
  on some of Qt's packages.
- **It's built on the pinned environment** when a change touches only the dev
  image. The workflow builds the environment again only if `env/environment/`
  isn't what `main` has. Otherwise the tests would run on an environment with
  another digest than the one studies use.
- **Tests that use YADE** run with pytest started *inside* YADE, not as
  plain `pytest`. YADE's Python package lives in an architecture-specific
  folder (`/usr/lib/<triplet>/yade-double/py`) that only the `yade` launcher
  puts on the path, and the launcher uses the system Python, which doesn't
  see the tools. What works, where `<script>` calls `pytest.main()` and
  exits with its result, so a failing test exits with 1:

  ```sh
  PYTHONPATH=/opt/forge/site:/opt/forge/tools/lib/python3.14/site-packages \
    yade -n -x <script>
  ```

  `forge test`'s full tier does this with `tests/simulation/run.py`, on one
  thread (`-j1`), and takes the tools' folder from the Python it runs in
  (`cli.simulation_tests`). It starts one YADE for each file of simulation
  tests, several at once, then one for the regression tests. YADE exits with the script's `sys.exit` status.
  Plain `pytest` leaves `tests/simulation/` out (`tests/conftest.py`).
- **pytest loads a plugin from Ubuntu:** `python3-typeguard`, installed for
  YADE, registers itself with pytest (`plugins: typeguard-…` in pytest's
  header). It does nothing unless asked, but it's an image package that
  changes how tests run: suspect it first if tests behave oddly.

When the environment image changes, regenerate `dev/environment.txt` from
it, then `dev/requirements.lock`:

```sh
docker run --rm --network none <environment image> python3 -I -c '
import os, sys
sys.path[:0] = os.environ["PYTHONPATH"].split(":")
from importlib.metadata import distributions
seen = {}
for d in distributions():
    seen.setdefault(d.metadata["Name"].lower().replace("_", "-"), d.version)
for n in sorted(seen): print(f"{n}=={seen[n]}")'
```

Its output replaces the lines of `dev/environment.txt` below the header.
Then:

```sh
docker run --rm -v "$PWD/env/dev":/work -w /work python:3.14-slim sh -c '
  pip install -q uv && uv pip compile requirements.in -c environment.txt \
    $(grep -v "^#" environment.txt | sed "s/==.*//; s/^/--no-emit-package /") \
    --universal --python-version 3.14 --generate-hashes --no-header -q \
    -o requirements.lock'
```

## The TeX image

Upstream `texlive/texlive:latest`: the full scheme, TeX Live 2026 (`tlmgr`
revision 80687), about 2.8 GB, for amd64 and arm64. Upstream only keeps
dated tags for past TeX Live years, so the digest alone pins it; the
digests go in `images.lock`. Checked on 2026-12-18: a test document using
amsmath, booktabs, siunitx, graphicx and hyperref compiles with `latexmk`,
with the network cut and as the host user.

## Regenerating the lock file

Edit `environment/requirements.in` (or `ubuntu.txt`), then run, from the
repo's root:

```sh
docker run --rm -v "$PWD/env/environment":/work -w /work python:3.14-slim \
  sh -c 'pip install -q uv && uv pip compile requirements.in -c ubuntu.txt \
    --no-emit-package typing-extensions --universal --python-version 3.14 \
    --generate-hashes --no-header -q -o requirements.lock'
```

Every package in `ubuntu.txt` also gets a `--no-emit-package`.

## Building locally

For development only; published images come from CI (QUAL-8):

```sh
docker build --platform linux/arm64 -t forge-yade-environment:dev env/environment
docker build --platform linux/arm64 --build-arg ENVIRONMENT=forge-yade-environment:dev \
  -f env/dev/Dockerfile -t forge-yade-dev:dev env
```
