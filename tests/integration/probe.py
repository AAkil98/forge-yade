# SPDX-License-Identifier: MIT
"""Stands in for forge's package in the integration tier (host.md §6).

run.sh puts it at src/forge_yade/__main__.py in a copy of the repo, so the
real `forge` script starts it in real containers. It compares the container
it finds itself in with the host contract, docs/interfaces/host.md §3 and
§4, and with what run.sh expects of this command. Then it exits with the
code run.sh asked for, or with 99 and what differs.
"""

from __future__ import annotations

import errno
import os
import socket
import subprocess
import sys
from pathlib import Path

CASE = Path("/forge/repo/case")
"""Where run.sh says what to expect: `expected` and `arguments`."""

WRITTEN = "written-by-the-probe"
"""The file left in every folder that can be written, for run.sh to find."""

FIXED = {
    "HOME": "/tmp",  # noqa: S108 - the contract's temporary storage
    "TMPDIR": "/tmp",  # noqa: S108 - the same
    "LANG": "C.UTF-8",
    "TZ": "UTC",
    "OMP_NUM_THREADS": "1",
    "OPENBLAS_NUM_THREADS": "1",
    "TERM": "dumb",  # run.sh's own
}
"""The variables every container gets, with their values (§4)."""

BY_MOUNT = {
    "/forge/store": "FORGE_DATA_STORE",
    "/forge/cache": "FORGE_INDEX_CACHE",
}
"""The variables that name a mount, set only when it's there (§4)."""

OF_THE_START = {"HOSTNAME", "PWD"}
"""Set by the runtime and by the container's shell, not by the script."""

OF_THE_RUNTIME = (
    "/proc",
    "/sys",
    "/dev",
    "/etc/hostname",
    "/etc/hosts",
    "/etc/resolv.conf",
)
"""The mounts every container has, whatever the script asks for."""

OUTSIDE = ("1.1.1.1", 443)
"""An address on the internet, without a name to look up."""

DIFFERS = 99


def mounts() -> dict[str, str]:
    """Return this container's own mounts, each `rw` or `ro`."""
    found = {}
    for line in Path("/proc/self/mountinfo").read_text().splitlines():
        target, options = line.split()[4:6]
        if target != "/" and not target.startswith(OF_THE_RUNTIME):
            found[target] = options.split(",")[0]
    return found


def written(folder: str) -> str:
    """Leave a file in a folder; return `rw`, or `ro` if the mount refuses.

    run.sh removes it after each command, so if it's already there, the script
    started two containers for one command.
    """
    try:
        (Path(folder) / WRITTEN).open("x").close()
    except OSError as error:
        return "ro" if error.errno == errno.EROFS else str(error)
    return "rw"


def network() -> str:
    """Return why an address outside can't be reached, or that it can."""
    try:
        socket.create_connection(OUTSIDE, timeout=5).close()
    except OSError as error:
        return errno.errorcode.get(error.errno or 0, str(error))
    return "reached"


def runs_a_program() -> bool:
    """Return whether the temporary storage may run programs."""
    program = Path(os.environ["TMPDIR"]) / "program"
    program.write_text("#!/bin/sh\nexit 0\n")
    program.chmod(0o755)
    try:
        done = subprocess.run([program], check=False)  # noqa: S603 - written above
    except PermissionError:
        return False
    return done.returncode == 0


def differences(want: dict[str, str], arguments: str) -> list[str]:
    """Return what differs from the contract and from what run.sh expects."""
    wanted_mounts = dict(pair.split(":") for pair in want["mounts"].split())
    variables = {
        **FIXED,
        "FORGE_ENVIRONMENT_ID": want["environment_id"],
        "FORGE_ARCH": want["arch"],
        **{name: at for at, name in BY_MOUNT.items() if at in wanted_mounts},
    }
    names = {*variables, *OF_THE_START, *want["image_variables"].split()}
    markers = sorted(path.name for path in Path("/etc/forge-yade").iterdir())
    found_mounts = mounts()
    compared: list[tuple[str, object, object]] = [
        ("arguments", "".join(f"{a}\n" for a in sys.argv[1:]), arguments),
        ("package", __file__, "/forge/repo/src/forge_yade/__main__.py"),
        ("working folder", str(Path.cwd()), "/forge/repo"),
        ("image", " ".join(markers), want["image"]),
        ("user", f"{os.getuid()}:{os.getgid()}", want["user"]),
        ("mounts", sorted(found_mounts.items()), sorted(wanted_mounts.items())),
        ("writing", {at: written(at) for at in found_mounts}, wanted_mounts),
        ("variables", sorted(os.environ), sorted(names)),
        ("values", {n: os.environ.get(n) for n in variables}, variables),
        ("network", network(), "ENETUNREACH"),
        ("a program in TMPDIR", runs_a_program(), True),
        ("a terminal", os.isatty(0) and os.isatty(1), False),
    ]
    return [
        f"{what}: {found!r}, not {wanted!r}"
        for what, found, wanted in compared
        if found != wanted
    ]


def main() -> int:
    """Compare, and return the exit code."""
    lines = (CASE / "expected").read_text().splitlines()
    want = dict(line.split("=", 1) for line in lines)
    found = differences(want, (CASE / "arguments").read_text())
    for difference in found:
        print(f"  {difference}", file=sys.stderr)
    return DIFFERS if found else int(want["exit_code"])


if __name__ == "__main__":
    sys.exit(main())
