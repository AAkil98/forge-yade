# 0007. Host contract: gaps found while writing the `forge` script

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-18
- **Changes:** the host contract, `docs/interfaces/host.md` §1, §3 and §4
  (ROAD-3); none in the spec

## Context

ARCH-10 wants each contract written before the code behind it. Preparing
the `forge` script against `docs/interfaces/host.md`, then running it with
real Docker, showed four gaps: the contract contradicts the spec in one
place, leaves one thing out, and sets up two things that don't work:

1. **The dev container's data store.** `host.md` §4 mounts the data store
   in every container. QUAL-4, §5.4 and Appendix A say `forge test` runs
   without one: tests make their own, and must not need an existing store.
   CI has no `forge.local.env` at all.
2. **What runs in the container.** The contract says the script "hands the
   command over", but not to what. The image holds no forge code (ENV-2):
   the package is in the mounted repo, at `/forge/repo/src`, which isn't on
   the image's `PYTHONPATH` (`/opt/forge/site`).
3. **`/tmp` won't run programs.** Docker mounts `--tmpfs /tmp` with
   `noexec` (checked on 2026-12-18, Docker 29.10.1 on the Mac: a script
   written to `/tmp` fails with exit 126). The script tests put a stand-in
   runtime in a temporary folder and run it, so they would fail under
   `forge test`. Other tools that unpack and run helpers in `TMPDIR` would
   too.
4. **`HOME` doesn't exist.** `HOME=/tmp/home` sits on the fresh tmpfs, and
   nothing creates it. Found on 2026-12-18 by a probe run through the
   script in both images; tools that write to `HOME` (matplotlib's config
   folder, for one) would fail or warn.

## Decision

1. §4 applies to every container unless §3 says otherwise. §3 says that
   `forge test` gets no data store: no `/forge/store` mount, no
   `FORGE_DATA_STORE` and no `FORGE_INDEX_CACHE`. It needs no
   `forge.local.env`, which it still reads for `FORGE_RUNTIME` if present.
2. The script runs, in the container,
   `sh -c 'PYTHONPATH="/forge/repo/src${PYTHONPATH:+:$PYTHONPATH}" exec python3 -P -m forge_yade "$@"' forge <arguments>`.
   It puts the repo's `src/` in front of the image's own `PYTHONPATH`, so
   the script doesn't need to know the image's folders. `-P` keeps the
   working directory (the repo's root) off Python's import path.
   `python3` is the first one on the image's `PATH`: the system's in the
   environment image, the tools' virtual environment in the dev image.
   The command is the first argument: the script looks only at `$1` to
   choose the container.
3. `/tmp` is mounted with `--tmpfs /tmp:exec`.
4. One addition: when the host's standard input and output are both
   terminals, the container gets one (`-it`), so Ctrl-C reaches it and
   output isn't held back. Like `TERM`, it changes only the display.
5. One detail written down: mounts use `--mount type=bind,…`, not `-v`.
   `-v` creates a missing host folder (as root, on Linux); `--mount`
   refuses it. The price: Docker reads `--mount` as CSV, so a mounted
   path can't contain a comma or a double quote (checked on 2026-12-18).
   `-v` has the same kind of limit, with colons.
6. `forge.local.env`'s values are checked against the forms §1's table
   gives (absolute paths, runtime names, `user@host:/absolute/path`), with
   the file and line, like the other errors. §1 listed only errors in
   lines and names. `FORGE_CLUSTER_*` values have no form until
   `cluster.md` (M3).
7. `HOME=/tmp`. The folder exists on every runtime, belongs to the
   container alone, and is gone when it stops.

## Alternatives considered

- **Mount a data store for `forge test` anyway:** contradicts QUAL-4, and
  CI would need a `forge.local.env`.
- **The script sets `PYTHONPATH=/forge/repo/src:/opt/forge/site`:** the
  script would hard-code a folder of the image, and break silently if the
  image moved it.
- **Add `/forge/repo/src` to the image's `PYTHONPATH`:** cleaner, but it
  changes the environment, which takes its own record and new pins
  (ENV-4). Worth doing at the next environment change; then the `sh -c`
  wrapper goes.
- **Keep `/tmp` noexec and give tests another folder:** every tool that
  runs helpers from `TMPDIR` would need the same workaround.
- **Keep `HOME=/tmp/home` and create it** (`mkdir -p "$HOME"` in the
  container's command): one more step in the script, for no gain over
  `/tmp`.

## Consequences

- CI can call `forge test` on a fresh checkout once the command exists.
- The package must provide `forge_yade/__main__.py`.
- The script holds one line of shell that runs inside the container.
  ShellCheck can't see into it, so the script tests run that line
  themselves, with a stand-in `python3`.
