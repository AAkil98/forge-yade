# Host contract: the `forge` script and its containers

- **Between:** the `forge` script on the host → the environment, dev and TeX
  containers (§5.5)
- **Requirements:** ARCH-7, ENV-5, ENV-6, ENV-9, ENV-10, DATA-2, REPRO-1,
  REPRO-6, QUAL-4, PAPER-9
- **Amended by:** decisions 0007, 0018 to 0021 and 0025
- **Version:** none; the script and the code it starts come from the same
  checkout

The script is POSIX `sh`. On the host it needs only git, a container runtime,
`uname`, `id` and, on a cluster, the scheduler (ENV-6). It chooses a
container and the container's access, then hands the command over. It holds
no other logic (ARCH-7).

## 1. Machine settings: `forge.local.env`

A gitignored file at the repo's root. The script reads it as data and never
executes it (no `.`, `source` or `eval`).

- **Grammar:** UTF-8 text, one `NAME=value` per line. No spaces around `=`.
  The value runs to the end of the line and is taken as is: no quotes,
  escapes or `$` expansion. Empty lines and lines starting with `#` are
  ignored.
- **Errors:** any other line, a repeated name, a name not listed below, or a
  value not of the form the table gives stops the script, which names the
  file, the line and the problem. `FORGE_CLUSTER_*` values get their form
  in `cluster.md` (M3); until then, any value is accepted.

| Name | Required | Meaning |
|---|---|---|
| `FORGE_DATA_STORE` | yes | absolute path of this machine's data store (DATA-2) |
| `FORGE_INDEX_CACHE` | no | absolute path of a local folder for the run index, when the data store is on a network drive (DATA-8) |
| `FORGE_RUNTIME` | no | `docker`, `podman` or `apptainer`; by default, the first of `docker` and `podman` found on the PATH |
| `FORGE_REMOTE_<NAME>` | no | another machine's data store, as `user@host:/absolute/path` (DATA-13) |
| `FORGE_CLUSTER_*` | no | cluster settings, defined in `cluster.md` at M3 (EXP-9) |

Secrets don't go in this file. The Zenodo token lives in `.secrets.local`
(gitignored, same grammar, one name: `ZENODO_TOKEN`). The script reads it
only for `forge release` (PAPER-9).

## 2. Which image, and the environment ID

- `env/images.lock` pins the images (ENV-5). Each line reads
  `<image> <arch> <repository>@sha256:<digest>`, where `<image>` is
  `environment`, `dev` or `tex`, and `<arch>` is `amd64` or `arm64`.
- The machine's architecture comes from `uname -m`: `x86_64` gives `amd64`;
  `arm64` and `aarch64` give `arm64`. Any other value stops the script.
- The script starts the image by its full reference, `repository@sha256:…`,
  never by tag. The runtime checks content against the digest when it
  pulls, so starting by digest is the check that the right image runs.
- The **environment ID** is the environment image's `sha256:…` digest for
  this architecture (ENV-9). It's passed in as `FORGE_ENVIRONMENT_ID`.
- **Marker files (REPRO-1):** the environment image contains
  `/etc/forge-yade/environment`, and the dev image adds `/etc/forge-yade/dev`.
  forge refuses to run without the first, and refuses runs and exhibit
  builds when the second is there.
- **Apptainer (ENV-10):** the SIF file is built from
  `docker://repository@sha256:<digest>` and stored as `<digest>.sif` on
  shared storage, with the SIF's own SHA-256 next to it. Before submitting,
  the script checks that checksum. *To verify at M3.*

## 3. Commands, containers and access

The command is the script's first argument. Unless the table says
otherwise, a command runs in the environment container with no network,
and gets what §4 gives every container.

| Command | Container | Extra access |
|---|---|---|
| `forge test` | dev, then TeX for each paper with built exhibits, unless `--quick` is given (decision 0019) | none, and no data store: no `/forge/store` or `/forge/cache` mount, no `FORGE_DATA_STORE` or `FORGE_INDEX_CACHE` (QUAL-4). It needs no `forge.local.env` (decision 0007) |
| `forge test --integration` | none of its own: the script hands over to `tests/integration/run.sh` on the host, with the runtime's name (decision 0025) | what the host user has. It starts containers through copies of the script, so each gets what this contract says |
| `forge paper build` | environment, then TeX for the manuscript | the TeX container sees only `papers/<paper>/`, at `/forge/paper` (decision 0018) |
| `forge paper check` | environment | none, and no data store, like `forge test`; it needs no `forge.local.env` (decision 0020) |
| `forge compare … --against <folder>` | environment | that folder, anywhere on the host, read-only at `/forge/against` (decision 0021) |
| `forge pull`, `forge push` | environment | network; SSH agent; `~/.ssh` read-only (DATA-13) |
| `forge import` | environment | network (ARCH-8) |
| `forge release` | environment | network; the token, mounted read-only at `/run/secrets/zenodo_token` (PAPER-9) |
| `forge submit` | environment writes the job scripts; then `sbatch` runs on the host | none in the container (ENV-10) |
| any command with `--from-archive <path>` | environment, with images loaded from the archive | the archive instead of the data store, read-only (PAPER-11) |

**The manuscript (decision 0018).** `forge paper build <paper>`, with exactly
that one argument, starts a second container once the first has succeeded.
It gets what §4 gives every container, except that `papers/<paper>/`,
mounted at `/forge/paper`, is its only mount and its working directory. Its
command is `latexmk -norc -pdf -interaction=nonstopmode -halt-on-error
-silent -outdir=build manuscript.tex`, so the PDF is
`papers/<paper>/build/manuscript.pdf`. If it fails, the script exits with 1
and names LaTeX's log. `forge test` compiles each paper the same way, once its
tests have passed (decision 0019).

**The other results (decision 0021).** For `forge compare` only, the script
looks for `--against <folder>` or `--against=<folder>` among the arguments. A
relative path starts from the folder the command was typed in. The folder must
exist, and is mounted by its real path. The arguments still reach the
container unchanged (§4), so messages name the folder as it was typed.

Host-side steps (§5.5): pulling images (after the runtime's own registry
login), compiling in the TeX container, `sbatch`, building SIF files, and
pushing the release tag with the host's git.

## 4. What every container gets

Unless §3 says otherwise (decision 0007):

| Aspect | Contract |
|---|---|
| Mounts | the repo at `/forge/repo` (also the working directory) and the data store at `/forge/store`. With `FORGE_INDEX_CACHE` set, that folder goes at `/forge/cache`. Nothing else. Each is `--mount type=bind,source=…,target=…`: a missing folder is an error, never created. Docker reads `--mount` as CSV, so these paths can't contain a comma or a double quote. |
| User | the host user. Docker: `--user "$(id -u):$(id -g)"`. Podman (rootless): `--userns=keep-id`. Apptainer: the default. |
| Temporary storage | `HOME=/tmp` and `TMPDIR=/tmp`, on a tmpfs that may run programs (`--tmpfs /tmp:exec`; Docker's default is `noexec`). Apptainer: `--containall`. Nothing written there outlives the container. |
| Network | cut off: `--network none` on Docker and Podman; `--net --network none` on Apptainer (*to verify per cluster*, §4.4) |
| Environment variables | the container starts with none from the host (Apptainer: `--cleanenv`). The script then sets exactly the variables below. |
| Terminal | `-it` when the host's standard input and output are both terminals, so Ctrl-C reaches the container; for display only, like `TERM` |
| Command | `sh -c 'PYTHONPATH="/forge/repo/src${PYTHONPATH:+:$PYTHONPATH}" exec python3 -P -m forge_yade "$@"' forge <arguments>`: the repo's package, in front of the image's own `PYTHONPATH`, with the script's arguments unchanged |

Variables set inside every container:

| Variable | Value |
|---|---|
| `FORGE_ENVIRONMENT_ID` | the digest (§2) |
| `FORGE_ARCH` | `amd64` or `arm64` |
| `FORGE_DATA_STORE`, `FORGE_INDEX_CACHE` | the paths inside the container (`/forge/store`, `/forge/cache`) |
| `HOME`, `TMPDIR` | as above |
| `LANG=C.UTF-8`, `TZ=UTC` | fixed, so the host's locale and time zone can't change how numbers or times are written |
| `OMP_NUM_THREADS=1`, `OPENBLAS_NUM_THREADS=1` | fixed (REPRO-5, CAL-6); a run that the study allows more threads sets its own |
| `TERM` | passed from the host, for display only |
| `SSH_AUTH_SOCK` | only for pull and push. Docker Desktop on macOS needs its own socket, `/run/host-services/ssh-auth.sock`. *To verify.* |

## 5. Exit codes and errors

The script passes the container's exit code through (0 success, 1 failure,
2 usage error; §5.5). Its own failures (a bad `forge.local.env`, a missing
digest, a runtime not found) exit with 1 and a message starting `forge:`. So
does a manuscript that doesn't compile (§3).

## 6. How it's tested

- **Script tests** (quick tier) run the script against a stand-in runtime on
  the PATH, which records the arguments it receives. For each command they
  check the image reference, user, mounts, variables, network flag and exit
  code (ENV-9, ARCH-8). They also check the parsing of `forge.local.env`,
  including every error case.
- **Integration tier** (`forge test --integration`, decision 0025): the script
  with a real runtime, the one it would use on this machine. In a copy of the
  repo, a probe takes the place of forge's package. From inside the container,
  it checks the image, user, mounts, variables, arguments and temporary
  storage, and that there's no network. The files written must belong to the
  host user, the exit code must come through, and the TeX container must
  compile the demo paper.
  - It runs with Docker on the Mac, and on Linux in the `integration` workflow.
    Docker Desktop shows every bind-mounted file as the Mac's user, whoever
    wrote it, so only Linux can check whose they are.
  - Podman gets it once a machine needs Podman, and Apptainer at M3.
- **Ctrl-C** was typed at a real `forge run` with Docker on the Mac, through a
  pseudo-terminal, on 2026-12-24: it stopped at once with exit code 130, and
  released its claims.

## 7. To verify

1. The SSH agent socket on Docker Desktop for macOS (§4).
2. Apptainer's `--net --network none` as an unprivileged user, on our
   cluster (§4.4).
3. That SIF checksums are stable when the same digest is converted twice;
   if not, keep the first SIF and treat it as the copy of record (M3).
4. Real Podman, before the first machine that needs it: set
   `FORGE_RUNTIME=podman`, then run the integration tier.
