# Images

The container images forge runs in (§4 of the spec). Machines pull them by
the digests pinned in `images.lock` and never build their own (ENV-5). CI
builds and publishes them (QUAL-8).

| Image | Definition | Holds |
|---|---|---|
| environment | `environment/Dockerfile` | Ubuntu 26.04, YADE and every dependency of runs and exhibit builds (ENV-1); no forge code (ENV-2) |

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
```
