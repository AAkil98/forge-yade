# 0025. The integration tier runs on the host, with Docker

- **Status:** accepted (merging this record is the approval)
- **Date:** 2026-12-24
- **Changes:** the host contract, `docs/interfaces/host.md`: `forge test
  --integration` starts no container of its own, and Podman is no longer
  checked at M1. Decision 0005's plan to run this tier with Podman on the Mac.
  No requirement

## Context

QUAL-5 asks for an integration tier at each milestone gate: the `forge` script
with each real container runtime we use. M1's gate is next, and the tier
didn't exist. The script tests use a stand-in for the runtime, so they check
what the script asks for, not what a container then gets.

Every other command runs in a container (ARCH-7), but a container can't start
others without access to the host's runtime, which would give it the whole
host.

The host contract planned this tier with Docker and Podman on the Mac. Nobody
runs forge with Podman. It's there for Linux servers that don't allow Docker,
and the cluster will use Apptainer (M3).

## Decision

1. **`./forge test --integration` hands over to a shell script on the host,**
   `tests/integration/run.sh`, with the name of the runtime it chose. It needs
   only POSIX tools, `mktemp` and the runtime.
2. **A probe takes the place of forge's package,** in a temporary copy of the
   repo. It compares the container it's in with the host contract, and
   the copy's own `forge` script starts it. The demo paper is compiled for real.
3. **It runs with Docker,** on the Mac before each gate, and on Linux in a
   workflow, `integration`. That one is started by hand, or by a pull request
   that changes the script or the tier.
4. **Podman waits for the first machine that needs it.** The script keeps its
   few lines for it, tested against the stand-in. The tier runs with whichever
   runtime the script chooses, so checking Podman takes one setting.
5. **Zenodo's sandbox joins the tier with the release flow** (PAPER-9, M5).

## Alternatives considered

- **Mount Docker's socket in the dev container:** keeps every command in a
  container, but whatever holds that socket controls the host.
- **Host-side tests in Python:** easier to write, but the host would then need
  Python, which ENV-6 avoids.
- **Podman now:** a second runtime in a virtual machine of its own, with
  another 4 GB of images, for a case nobody has.
- **Removing Podman from the script:** less code, but the contract and its tests
  would change now, and back again for the first server without Docker.
- **The tier on every push:** it takes seconds, but the full tier already uses
  most of its 15 minutes, and the script rarely changes.

## Consequences

- With Docker on the Mac, the tier takes about 5 seconds once the images are
  there.
- A change to the container's access needs a change to the probe as well as to
  the script tests.
- Who owns the files is checked on Linux only: Docker Desktop hides it.
