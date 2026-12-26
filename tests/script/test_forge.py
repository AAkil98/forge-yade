# SPDX-License-Identifier: MIT
"""Script tests of the forge entry script (ENV-9, docs/interfaces/host.md).

Each test runs a copy of `./forge` in a made-up repo, with a PATH that holds
only a stand-in container runtime and the POSIX tools the script needs
(ENV-6). The stand-in records its arguments and exits with a chosen code.
Every test runs under dash, and under bash in POSIX mode, as macOS's
/bin/sh is.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "forge"
SHELLS = {"dash": ("dash",), "bash": ("bash", "--posix")}

ENVIRONMENT = "ghcr.io/example/forge-yade-environment"
DEV = "ghcr.io/example/forge-yade-dev"
TEX = "docker.io/example/texlive"


def digest(char: str) -> str:
    """Return a made-up digest: one hex character, 64 times."""
    return "sha256:" + char * 64


PINS = {
    ("environment", "amd64"): f"{ENVIRONMENT}@{digest('1')}",
    ("environment", "arm64"): f"{ENVIRONMENT}@{digest('2')}",
    ("dev", "amd64"): f"{DEV}@{digest('3')}",
    ("dev", "arm64"): f"{DEV}@{digest('4')}",
    ("tex", "amd64"): f"{TEX}@{digest('5')}",
    ("tex", "arm64"): f"{TEX}@{digest('6')}",
}
LOCK = "".join(f"{image} {arch} {ref}\n" for (image, arch), ref in PINS.items())

# The command the container runs (host.md §4, decision 0007).
INNER = (
    'PYTHONPATH="/forge/repo/src${PYTHONPATH:+:$PYTHONPATH}"'
    ' exec python3 -P -m forge_yade "$@"'
)

# Runtime options that take a value, so the parser below can find the image.
WITH_VALUE = {"--network", "--mount", "-w", "--tmpfs", "-e", "--user"}


def executable(path: Path, text: str) -> None:
    """Write a shell script that may be run."""
    path.write_text(text)
    path.chmod(0o755)


def which(tool: str) -> str:
    """Return the absolute path of a tool on the test's own PATH."""
    found = shutil.which(tool)
    assert found is not None, f"{tool} isn't installed"
    return found


@dataclass
class Container:
    """One `run` call to the stand-in runtime, taken apart."""

    runtime: str
    options: list[tuple[str, str | None]]
    image: str
    command: list[str]

    def values(self, option: str) -> list[str]:
        """Return every value given to an option, in order."""
        return [v for o, v in self.options if o == option and v is not None]

    def flags(self) -> list[str]:
        """Return the options given without a value."""
        return [o for o, v in self.options if v is None]

    def variables(self) -> dict[str, str | None]:
        """Return the -e variables: a bare name, as passed from the host, is None."""
        pairs = (e.partition("=") for e in self.values("-e"))
        return {name: (value if sep else None) for name, sep, value in pairs}

    def mounts(self) -> dict[str, str]:
        """Return each bind mount's source, by its target."""
        found: dict[str, str] = {}
        for spec in self.values("--mount"):
            fields: dict[str, str] = {}
            for field in spec.split(","):
                key, _, value = field.partition("=")
                fields[key] = value
            assert fields["type"] == "bind"
            found[fields["target"]] = fields["source"]
        return found


def container(call: list[str]) -> Container:
    """Take a recorded `<runtime> run …` call apart."""
    runtime, subcommand, *rest = call
    assert subcommand == "run"
    options: list[tuple[str, str | None]] = []
    i = 0
    while rest[i].startswith("-"):
        if rest[i] in WITH_VALUE:
            options.append((rest[i], rest[i + 1]))
            i += 2
        else:
            options.append((rest[i], None))
            i += 1
    return Container(runtime, options, rest[i], rest[i + 1 :])


@dataclass
class Result:
    """What one run of the script did."""

    returncode: int
    stderr: str
    calls: list[list[str]]

    def container(self) -> Container:
        """Return the one container started; fail if there isn't exactly one."""
        assert self.returncode == 0, self.stderr
        assert len(self.calls) == 1, self.calls
        return container(self.calls[0])

    def stopped(self, message: str) -> None:
        """Check that the script stopped with this message, starting nothing."""
        assert self.returncode == 1
        assert self.stderr.startswith("forge: "), self.stderr
        assert message in self.stderr, self.stderr
        assert self.calls == []


class Host:
    """A made-up host: a repo holding the script, a data store and a PATH."""

    def __init__(self, root: Path, shell: tuple[str, ...]) -> None:
        """Set up a host with Docker on arm64 and a valid forge.local.env."""
        self.root = root
        self.repo = root / "repo"
        self.store = root / "store"
        self.bin = root / "bin"
        self.calls = root / "calls"
        for folder in (self.repo / "env", self.store, self.bin, self.calls):
            folder.mkdir(parents=True)
        shutil.copy(SCRIPT, self.repo / "forge")
        self.lock(LOCK)
        self.settings(f"FORGE_DATA_STORE={self.store}\n")
        for tool in ("dirname", "id"):
            self.link(tool)
        self.uname("aarch64")
        self.runtime("docker")
        self.shell = [which(shell[0]), *shell[1:]]

    def link(self, tool: str) -> None:
        """Put the real tool on the PATH."""
        (self.bin / tool).symlink_to(which(tool))

    def uname(self, machine: str) -> None:
        """Put a stand-in uname on the PATH, which answers this machine."""
        executable(self.bin / "uname", f"#!/bin/sh\necho {machine}\n")

    def runtime(self, name: str, exit_code: int = 0, *later: int) -> None:
        """Put a stand-in runtime on the PATH: one file of arguments per call.

        It exits with `exit_code`; if `later` gives more, one for each call.
        """
        codes = " ".join(str(code) for code in (exit_code, *later))
        executable(
            self.bin / name,
            "#!/bin/sh\n"
            "i=0\n"
            f'while [ -e "{self.calls}/$i" ]; do i=$((i + 1)); done\n'
            f'printf \'%s\\0\' {name} "$@" > "{self.calls}/$i"\n'
            f"set -- {codes}\n"
            '[ "$#" -eq 1 ] || shift "$i"\n'
            'exit "$1"\n',
        )

    def remove(self, tool: str) -> None:
        """Take a tool off the PATH."""
        (self.bin / tool).unlink()

    def lock(self, text: str) -> None:
        """Write env/images.lock."""
        (self.repo / "env" / "images.lock").write_text(text)

    def settings(self, text: str) -> None:
        """Write forge.local.env."""
        (self.repo / "forge.local.env").write_text(text)

    def run(
        self,
        *args: str,
        env: dict[str, str] | None = None,
        terminal: bool = False,
    ) -> Result:
        """Run the script with these arguments; only PATH comes from the test."""
        command = [*self.shell, str(self.repo / "forge"), *args]
        environ = {"PATH": str(self.bin), **(env or {})}
        if terminal:
            primary, secondary = os.openpty()
            try:
                done = subprocess.run(  # noqa: S603 - arguments built by this test
                    command,
                    env=environ,
                    stdin=secondary,
                    stdout=secondary,
                    stderr=subprocess.PIPE,
                    text=True,
                    check=False,
                )
            finally:
                os.close(primary)
                os.close(secondary)
        else:
            done = subprocess.run(  # noqa: S603 - arguments built by this test
                command,
                env=environ,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                check=False,
            )
        return Result(done.returncode, done.stderr, self.recorded())

    def recorded(self) -> list[list[str]]:
        """Return the stand-in runtime's calls, in order."""
        calls: list[list[str]] = []
        i = 0
        while (path := self.calls / str(i)).exists():
            calls.append(path.read_text().split("\0")[:-1])
            i += 1
        return calls

    def forget(self) -> None:
        """Forget the calls recorded so far."""
        for path in self.calls.iterdir():
            path.unlink()


@pytest.fixture(params=list(SHELLS.values()), ids=list(SHELLS))
def host(request: pytest.FixtureRequest, tmp_path: Path) -> Host:
    """Return a made-up host, once for each shell."""
    shell: tuple[str, ...] = request.param
    return Host(tmp_path, shell)


@pytest.mark.req("ENV-9", "ENV-5", "ARCH-8", "REPRO-4", "DATA-2")
def test_a_command_starts_exactly_the_container_the_contract_describes(
    host: Host,
) -> None:
    """The environment image by digest, as the host user, with nothing else."""
    # The hyphen keeps the secret from turning up by chance in the name of a
    # temporary folder, which the mounts below hold: tempfile never uses one.
    host_variables = {"TERM": "xterm", "SECRET": "s3-cret", "HOME": "/home/me"}
    result = host.run("run", "density-sweep", env=host_variables)
    assert result.returncode == 0, result.stderr
    # One call only: the script never pulls by tag or builds an image (ENV-5).
    assert result.calls == [
        [
            "docker",
            "run",
            "--rm",
            *("--network", "none"),
            *("--mount", f"type=bind,source={host.repo.resolve()},target=/forge/repo"),
            *("-w", "/forge/repo"),
            *("--tmpfs", "/tmp:exec"),  # noqa: S108 - a path in the container
            *("-e", "HOME=/tmp", "-e", "TMPDIR=/tmp"),
            *("-e", f"FORGE_ENVIRONMENT_ID={digest('2')}", "-e", "FORGE_ARCH=arm64"),
            *("-e", "LANG=C.UTF-8", "-e", "TZ=UTC"),
            *("-e", "OMP_NUM_THREADS=1", "-e", "OPENBLAS_NUM_THREADS=1"),
            *("-e", "TERM"),
            *("--user", f"{os.getuid()}:{os.getgid()}"),
            *("--mount", f"type=bind,source={host.store},target=/forge/store"),
            *("-e", "FORGE_DATA_STORE=/forge/store"),
            PINS["environment", "arm64"],
            *("sh", "-c", INNER, "forge", "run", "density-sweep"),
        ]
    ]
    assert not any("s3-cret" in arg or "/home/me" in arg for arg in result.calls[0])


@pytest.mark.req("QUAL-4", "ENV-9")
def test_forge_test_runs_in_the_dev_image_without_a_data_store(host: Host) -> None:
    """No store, cache or store variables, even when forge.local.env sets them."""
    cache = host.root / "cache"
    cache.mkdir()
    host.settings(f"FORGE_DATA_STORE={host.store}\nFORGE_INDEX_CACHE={cache}\n")
    started = host.run("test", "--quick").container()
    assert started.image == PINS["dev", "arm64"]
    assert started.mounts() == {"/forge/repo": str(host.repo.resolve())}
    variables = started.variables()
    assert "FORGE_DATA_STORE" not in variables
    assert "FORGE_INDEX_CACHE" not in variables
    # The environment ID is still the environment image's (ENV-9).
    assert variables["FORGE_ENVIRONMENT_ID"] == digest("2")
    assert started.values("--network") == ["none"]
    assert started.command[-2:] == ["test", "--quick"]


@pytest.mark.req("QUAL-4")
def test_forge_test_needs_no_forge_local_env(host: Host) -> None:
    """A fresh checkout, as in CI, can run the tests."""
    (host.repo / "forge.local.env").unlink()
    assert host.run("test").container().image == PINS["dev", "arm64"]


@pytest.mark.req("QUAL-5")
def test_the_integration_tier_runs_on_the_host(host: Host) -> None:
    """With the runtime the script chose, and no container of the script's own."""
    host.link("sh")
    tier = host.repo / "tests/integration/run.sh"
    tier.parent.mkdir(parents=True)
    tier.write_text('echo "the tier, with $*" >&2\nexit 7\n')
    done = host.run("test", "--integration")
    assert (done.returncode, done.calls) == (7, [])
    assert done.stderr == "the tier, with docker\n"


@pytest.mark.req("QUAL-5")
@pytest.mark.parametrize(
    "argv",
    [("test", "--integration", "--quick"), ("test", "--quick", "--integration")],
    ids=" ".join,
)
def test_the_integration_tier_takes_no_other_argument(
    host: Host, argv: tuple[str, ...]
) -> None:
    """The package refuses them, as it does any bad usage."""
    assert host.run(*argv).container().command[-3:] == list(argv)


@pytest.mark.req("ARCH-8", "REPRO-4", "ENV-9")
@pytest.mark.parametrize(
    "args",
    [(), ("check", "s"), ("plan", "s"), ("run", "s"), ("status", "s"), ("test",)],
)
def test_commands_env9_does_not_list_get_no_network(
    host: Host, args: tuple[str, ...]
) -> None:
    """The network is cut off, and nothing turns it back on."""
    started = host.run(*args).container()
    assert started.values("--network") == ["none"]
    assert [o for o, _ in started.options if o.startswith("--net")] == ["--network"]


@pytest.mark.req("ENV-9")
@pytest.mark.parametrize(
    ("machine", "arch"),
    [("x86_64", "amd64"), ("aarch64", "arm64"), ("arm64", "arm64")],
)
def test_the_image_matches_the_machine_architecture(
    host: Host, machine: str, arch: str
) -> None:
    """Each architecture gets its own digest, never the multi-arch index."""
    host.uname(machine)
    started = host.run("plan", "s").container()
    assert started.image == PINS["environment", arch]
    environment_digest = PINS["environment", arch].split("@")[1]
    assert started.variables()["FORGE_ARCH"] == arch
    assert started.variables()["FORGE_ENVIRONMENT_ID"] == environment_digest
    host.forget()
    tests = host.run("test").container()
    assert tests.image == PINS["dev", arch]
    assert tests.variables()["FORGE_ENVIRONMENT_ID"] == environment_digest


@pytest.mark.req("ENV-9")
def test_an_unknown_architecture_stops_the_script(host: Host) -> None:
    """Only amd64 and arm64 have images."""
    host.uname("riscv64")
    host.run("plan", "s").stopped("unsupported architecture: riscv64")


@pytest.mark.req("ENV-5", "ENV-9")
@pytest.mark.parametrize(
    ("lock", "message"),
    [
        (
            LOCK.replace(f"environment arm64 {PINS['environment', 'arm64']}\n", ""),
            "pins no environment image for arm64",
        ),
        (
            LOCK + f"environment arm64 {ENVIRONMENT}@{digest('7')}\n",
            "pins the environment image for arm64 twice",
        ),
        (
            LOCK.replace(PINS["environment", "arm64"], f"{ENVIRONMENT}:latest"),
            "isn't pinned by digest",
        ),
        (
            LOCK.replace(PINS["environment", "arm64"], f"{ENVIRONMENT}@sha256:abc"),
            "bad digest",
        ),
        (
            LOCK.replace(PINS["environment", "arm64"], f"{ENVIRONMENT}@{digest('A')}"),
            "bad digest",
        ),
        (
            LOCK.replace(PINS["environment", "arm64"], f"@{digest('2')}"),
            "isn't pinned by digest",
        ),
    ],
    ids=["missing", "twice", "tag", "short", "uppercase", "no-repository"],
)
def test_a_bad_lock_stops_the_script(host: Host, lock: str, message: str) -> None:
    """Images start only by a well-formed digest from env/images.lock."""
    host.lock(lock)
    host.run("plan", "s").stopped(message)


@pytest.mark.req("ENV-5")
def test_a_missing_lock_stops_the_script(host: Host) -> None:
    """There is no fallback to a tag or a build."""
    (host.repo / "env" / "images.lock").unlink()
    host.run("plan", "s").stopped("images.lock is missing")


@pytest.mark.req("ENV-9")
def test_a_missing_dev_pin_stops_forge_test(host: Host) -> None:
    """The tests need the dev image for this architecture."""
    host.lock(LOCK.replace(f"dev arm64 {PINS['dev', 'arm64']}\n", ""))
    host.run("test").stopped("pins no dev image for arm64")


@pytest.mark.req("ENV-9")
def test_podman_runs_rootless_as_the_host_user(host: Host) -> None:
    """Podman maps the host user with keep-id instead of --user."""
    host.remove("docker")
    host.runtime("podman")
    started = host.run("plan", "s").container()
    assert started.runtime == "podman"
    assert "--userns=keep-id" in started.flags()
    assert started.values("--user") == []


@pytest.mark.req("ENV-9")
def test_docker_comes_before_podman_unless_forge_runtime_says(host: Host) -> None:
    """By default, the first of docker and podman found; FORGE_RUNTIME wins."""
    host.runtime("podman")
    assert host.run("plan", "s").container().runtime == "docker"
    host.settings(f"FORGE_DATA_STORE={host.store}\nFORGE_RUNTIME=podman\n")
    host.forget()
    assert host.run("plan", "s").container().runtime == "podman"


@pytest.mark.req("ENV-9", "ENV-6")
def test_no_runtime_on_the_path_stops_the_script(host: Host) -> None:
    """The script needs a container runtime, and nothing else to install."""
    host.remove("docker")
    host.run("plan", "s").stopped("no container runtime")


@pytest.mark.req("ENV-9")
@pytest.mark.parametrize(
    ("runtime", "message"),
    [
        ("podman", "podman isn't on the PATH"),
        ("apptainer", "apptainer isn't supported yet"),
    ],
)
def test_an_unusable_forge_runtime_stops_the_script(
    host: Host, runtime: str, message: str
) -> None:
    """A runtime set in forge.local.env is used or refused, never replaced."""
    host.settings(f"FORGE_DATA_STORE={host.store}\nFORGE_RUNTIME={runtime}\n")
    host.run("plan", "s").stopped(message)


@pytest.mark.req("DATA-2", "ENV-9")
def test_forge_local_env_is_read_as_data(host: Host) -> None:
    """Skip comments and empty lines, accept every allowed name, keep values as is."""
    store = host.root / "my store $HOME x=y"
    store.mkdir()
    host.settings(
        "# this machine\n"
        "\n"
        "FORGE_REMOTE_LAB_2=me@lab:/data/forge\n"
        "FORGE_CLUSTER_ACCOUNT=abc\n"
        "FORGE_RUNTIME=docker\n"
        f"FORGE_DATA_STORE={store}"  # the last line has no newline
    )
    started = host.run("plan", "s").container()
    assert started.mounts()["/forge/store"] == str(store)


@pytest.mark.req("DATA-2")
def test_forge_local_env_is_never_executed(host: Host) -> None:
    """A command in the file is an error, never run; nor is a $(…) value."""
    marker = host.root / "ran"
    host.settings(f"echo > {marker}\n")
    host.run("plan", "s").stopped("forge.local.env:1: expected NAME=value")
    host.settings(f"FORGE_DATA_STORE=/nowhere$(echo > {marker})\n")
    host.run("plan", "s").stopped("FORGE_DATA_STORE isn't a folder: /nowhere$(echo")
    assert not marker.exists()


REMOTE_FORM = "FORGE_REMOTE_LAB must be user@host:/absolute/path"


@pytest.mark.req("DATA-2")
@pytest.mark.parametrize(
    ("text", "line", "message"),
    [
        ("FORGE_DATA_STORE={store}\nnot a setting\n", 2, "expected NAME=value"),
        ("  # an indented comment\n", 1, "expected NAME=value"),
        ("FORGE_DATA_STORE ={store}\n", 1, "no spaces around '='"),
        ("FORGE_DATA_STORE= {store}\n", 1, "no spaces around '='"),
        (
            "FORGE_DATA_STORE={store}\nFORGE_DATA_STORE={store}\n",
            2,
            "FORGE_DATA_STORE is set twice",
        ),
        ("FORGE_DATA_STORE={store}\nFORGE_COLOR=1\n", 2, "unknown name FORGE_COLOR"),
        ("FORGE_REMOTE_=me@lab:/data\n", 1, "unknown name FORGE_REMOTE_"),
        ("FORGE_REMOTE_lab=me@lab:/data\n", 1, "unknown name FORGE_REMOTE_lab"),
        ("forge_runtime=docker\n", 1, "unknown name forge_runtime"),
        ("FORGE_DATA_STORE=store\n", 1, "FORGE_DATA_STORE must be an absolute path"),
        ("FORGE_INDEX_CACHE=\n", 1, "FORGE_INDEX_CACHE must be an absolute path"),
        ("FORGE_RUNTIME=lxc\n", 1, "FORGE_RUNTIME must be docker, podman or apptainer"),
        ("FORGE_REMOTE_LAB=lab:/data\n", 1, REMOTE_FORM),
        ("FORGE_REMOTE_LAB=@lab:/data\n", 1, REMOTE_FORM),
        ("FORGE_REMOTE_LAB=me@:/data\n", 1, REMOTE_FORM),
        ("FORGE_REMOTE_LAB=me@lab:data\n", 1, REMOTE_FORM),
        ("FORGE_REMOTE_LAB=me@lab\n", 1, REMOTE_FORM),
        ("FORGE_REMOTE_LAB=\n", 1, REMOTE_FORM),
    ],
    ids=[
        "no-equals",
        "indented-comment",
        "space-before",
        "space-after",
        "twice",
        "unknown",
        "empty-suffix",
        "lowercase-suffix",
        "lowercase",
        "relative-store",
        "empty-cache",
        "runtime",
        "remote-no-user",
        "remote-empty-user",
        "remote-empty-host",
        "remote-relative-path",
        "remote-no-path",
        "remote-empty",
    ],
)
def test_a_bad_forge_local_env_names_the_file_line_and_problem(
    host: Host, text: str, line: int, message: str
) -> None:
    """Every error stops the script, even for forge test, before any container."""
    host.settings(text.format(store=host.store))
    for args in (("plan", "s"), ("test",)):
        host.run(*args).stopped(f"forge.local.env:{line}: {message}")


@pytest.mark.req("DATA-2")
@pytest.mark.parametrize(
    ("text", "message"),
    [
        (None, "forge.local.env is missing; it must set FORGE_DATA_STORE"),
        ("FORGE_RUNTIME=docker\n", "forge.local.env must set FORGE_DATA_STORE"),
        ("FORGE_DATA_STORE=/no/such/folder\n", "FORGE_DATA_STORE isn't a folder"),
        (
            "FORGE_DATA_STORE={store}\nFORGE_INDEX_CACHE=/no/such/folder\n",
            "FORGE_INDEX_CACHE isn't a folder",
        ),
    ],
    ids=["no-file", "not-set", "no-store", "no-cache"],
)
def test_the_data_store_comes_only_from_forge_local_env(
    host: Host, text: str | None, message: str
) -> None:
    """Commands other than forge test stop without an existing data store."""
    if text is None:
        (host.repo / "forge.local.env").unlink()
    else:
        host.settings(text.format(store=host.store))
    host.run("plan", "s").stopped(message)


@pytest.mark.req("ENV-9")
def test_the_index_cache_is_mounted_when_set(host: Host) -> None:
    """FORGE_INDEX_CACHE goes at /forge/cache, with its variable (DATA-8)."""
    cache = host.root / "cache"
    cache.mkdir()
    host.settings(f"FORGE_DATA_STORE={host.store}\nFORGE_INDEX_CACHE={cache}\n")
    started = host.run("plan", "s").container()
    assert started.mounts() == {
        "/forge/repo": str(host.repo.resolve()),
        "/forge/store": str(host.store),
        "/forge/cache": str(cache),
    }
    assert started.variables()["FORGE_INDEX_CACHE"] == "/forge/cache"


@pytest.mark.req("ENV-9")
def test_the_repo_is_found_from_the_script_s_own_path(host: Host) -> None:
    """Run as `sh forge` from the repo, the repo is still what's mounted."""
    done = subprocess.run(  # noqa: S603 - arguments built by this test
        [*host.shell, "forge", "plan", "s"],
        cwd=host.repo,
        env={"PATH": str(host.bin)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    started = container(host.recorded()[0])
    assert started.mounts()["/forge/repo"] == str(host.repo.resolve())


@pytest.mark.req("ENV-9")
def test_arguments_reach_the_container_unchanged(host: Host) -> None:
    """Spaces, empty arguments and shell syntax are passed as they are."""
    args = ("run", "a b", "", "$HOME", "*", "--jobs=2")
    assert host.run(*args).container().command == ["sh", "-c", INNER, "forge", *args]


@pytest.mark.req("ENV-9")
@pytest.mark.parametrize("code", [0, 1, 2, 125])
def test_the_container_s_exit_code_is_passed_through(host: Host, code: int) -> None:
    """0 success, 1 failure, 2 usage error, and the runtime's own codes."""
    host.runtime("docker", exit_code=code)
    assert host.run("plan", "s").returncode == code


@pytest.mark.req("ENV-9")
def test_a_terminal_is_given_only_to_a_terminal(host: Host) -> None:
    """-it when the host's input and output are terminals, for display only."""
    assert "-it" not in host.run("plan", "s").container().flags()
    host.forget()
    assert "-it" in host.run("plan", "s", terminal=True).container().flags()


@pytest.mark.req("ENV-9")
@pytest.mark.parametrize(
    ("image_path", "expected"),
    [("/opt/forge/site", "/forge/repo/src:/opt/forge/site"), (None, "/forge/repo/src")],
)
def test_the_container_command_puts_the_package_first(
    host: Host, image_path: str | None, expected: str
) -> None:
    """The command in the container keeps the image's PYTHONPATH behind src/."""
    out = host.root / "python3.out"
    executable(
        host.bin / "python3",
        f'#!/bin/sh\nprintf \'%s\\0\' "$PYTHONPATH" "$@" > "{out}"\n',
    )
    shell_c, flag, inner, name, *args = host.run("check", "a b").container().command
    assert (shell_c, flag, name) == ("sh", "-c", "forge")
    env = {"PATH": str(host.bin)}
    if image_path is not None:
        env["PYTHONPATH"] = image_path
    subprocess.run(  # noqa: S603 - arguments built by this test
        [*host.shell, "-c", inner, name, *args], env=env, check=True
    )
    assert out.read_text().split("\0")[:-1] == [
        expected,
        *("-P", "-m", "forge_yade", "check", "a b"),
    ]


@pytest.mark.req("ENV-6")
def test_the_script_needs_only_posix_tools_and_the_runtime(host: Host) -> None:
    """With the real uname, a PATH of dirname, id, uname and docker is enough."""
    host.remove("uname")
    host.link("uname")
    assert sorted(p.name for p in host.bin.iterdir()) == [
        "dirname",
        "docker",
        "id",
        "uname",
    ]
    machine = os.uname().machine
    arch = {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}[machine]
    assert host.run("plan", "s").container().image == PINS["environment", arch]


# Building a paper: PAPER-7 and decision 0018.


@pytest.mark.req("PAPER-7", "ENV-9")
def test_forge_paper_build_compiles_the_manuscript_after_the_exhibits(
    host: Host,
) -> None:
    """In the TeX image, which sees the paper's folder and nothing else."""
    result = host.run("paper", "build", "demo")
    assert result.returncode == 0, result.stderr
    exhibits, manuscript = (container(call) for call in result.calls)
    assert exhibits.image == PINS["environment", "arm64"]
    assert set(exhibits.mounts()) == {"/forge/repo", "/forge/store"}
    assert exhibits.command == [*("sh", "-c", INNER, "forge"), "paper", "build", "demo"]
    assert manuscript.image == PINS["tex", "arm64"]
    folder = host.repo.resolve() / "papers" / "demo"
    assert manuscript.mounts() == {"/forge/paper": str(folder)}
    assert manuscript.values("-w") == ["/forge/paper"]
    assert manuscript.values("--network") == ["none"]
    assert manuscript.values("--user") == [f"{os.getuid()}:{os.getgid()}"]
    assert set(manuscript.variables()) == set(exhibits.variables()) - {
        "FORGE_DATA_STORE"
    }
    assert manuscript.command == [
        *("latexmk", "-norc", "-pdf", "-interaction=nonstopmode", "-halt-on-error"),
        *("-silent", "-outdir=build", "manuscript.tex"),
    ]


@pytest.mark.req("PAPER-7")
@pytest.mark.parametrize("code", [1, 2, 130])
def test_exhibits_that_cant_be_built_stop_the_build(host: Host, code: int) -> None:
    """The manuscript isn't compiled with old exhibits, and the code is passed on."""
    host.runtime("docker", code)
    result = host.run("paper", "build", "demo")
    assert result.returncode == code
    assert len(result.calls) == 1


@pytest.mark.req("PAPER-7")
def test_a_manuscript_that_doesnt_compile_fails_the_build(host: Host) -> None:
    """With 1, whatever latexmk's code is, and the log's name."""
    host.runtime("docker", 0, 12)
    result = host.run("paper", "build", "demo")
    assert result.returncode == 1
    assert len(result.calls) == 2  # noqa: PLR2004 - the exhibits, then TeX
    assert "forge: demo's manuscript wasn't compiled" in result.stderr
    assert "papers/demo/build/manuscript.log" in result.stderr


@pytest.mark.req("PAPER-7", "ENV-9")
@pytest.mark.parametrize(
    "args",
    [
        ("paper", "build"),
        ("paper", "build", "--help"),
        ("paper", "build", "../store"),
        ("paper", "build", "Demo"),
        ("paper", "build", ""),
        ("paper", "build", "demo", "other"),
        ("paper", "check", "demo"),
        ("paper",),
    ],
)
def test_only_a_papers_name_starts_the_tex_container(
    host: Host, args: tuple[str, ...]
) -> None:
    """The command itself answers anything else, so no other folder is mounted."""
    started = host.run(*args).container()
    assert started.image == PINS["environment", "arm64"]
    assert started.command[4:] == list(args)


@pytest.mark.req("PAPER-7", "ENV-5")
def test_a_missing_tex_pin_stops_the_build_before_the_exhibits(host: Host) -> None:
    """Rather than after them."""
    host.lock(LOCK.replace(f"tex arm64 {PINS['tex', 'arm64']}\n", ""))
    host.run("paper", "build", "demo").stopped("pins no tex image for arm64")


def add_paper(host: Host, name: str, *, exhibits: bool) -> None:
    """Add a paper to the made-up repo, with or without built exhibits."""
    folder = host.repo / "papers" / name
    (folder / "exhibits").mkdir(parents=True)
    (folder / "paper.toml").touch()
    if exhibits:
        (folder / "exhibits" / "provenance.json").touch()


@pytest.mark.req("PAPER-6", "ENV-9")
def test_the_full_tier_compiles_each_paper_without_the_data_store(host: Host) -> None:
    """After the tests, from its committed exhibits, seeing only its folder."""
    for name in ("demo", "second"):
        add_paper(host, name, exhibits=True)
    (host.repo / "forge.local.env").unlink()  # as in CI
    result = host.run("test")
    assert result.returncode == 0, result.stderr
    tests, *manuscripts = (container(call) for call in result.calls)
    assert tests.image == PINS["dev", "arm64"]
    assert [m.image for m in manuscripts] == [PINS["tex", "arm64"]] * 2
    papers = host.repo.resolve() / "papers"
    assert [m.mounts() for m in manuscripts] == [
        {"/forge/paper": str(papers / name)} for name in ("demo", "second")
    ]
    assert not any("FORGE_DATA_STORE" in m.variables() for m in manuscripts)


@pytest.mark.req("PAPER-6")
def test_a_paper_that_doesnt_compile_fails_the_full_tier(host: Host) -> None:
    """The error names it."""
    add_paper(host, "demo", exhibits=True)
    host.runtime("docker", 0, 12)
    result = host.run("test")
    assert result.returncode == 1
    assert "forge: demo's manuscript wasn't compiled" in result.stderr


@pytest.mark.req("PAPER-6", "QUAL-5")
def test_failing_tests_compile_nothing(host: Host) -> None:
    """The full tier has already failed."""
    add_paper(host, "demo", exhibits=True)
    host.runtime("docker", 1)
    result = host.run("test")
    assert result.returncode == 1
    assert len(result.calls) == 1


@pytest.mark.req("PAPER-6", "QUAL-5")
@pytest.mark.parametrize(
    ("args", "exhibits"), [(("test", "--quick"), True), (("test",), False)]
)
def test_only_the_full_tier_compiles_papers_with_exhibits(
    host: Host, args: tuple[str, ...], *, exhibits: bool
) -> None:
    """The quick tier stays quick, and a new paper's exhibits come after it (0018)."""
    add_paper(host, "demo", exhibits=exhibits)
    assert host.run(*args).container().image == PINS["dev", "arm64"]


@pytest.mark.req("PAPER-8", "ENV-9")
def test_forge_paper_check_needs_no_data_store(host: Host) -> None:
    """Nor forge.local.env, so any clone can check a paper (decision 0020)."""
    cache = host.root / "cache"
    cache.mkdir()
    host.settings(f"FORGE_DATA_STORE={host.store}\nFORGE_INDEX_CACHE={cache}\n")
    for _ in range(2):
        started = host.run("paper", "check", "demo").container()
        assert started.image == PINS["environment", "arm64"]
        assert started.mounts() == {"/forge/repo": str(host.repo.resolve())}
        assert not {"FORGE_DATA_STORE", "FORGE_INDEX_CACHE"} & set(started.variables())
        (host.repo / "forge.local.env").unlink(missing_ok=True)
        host.forget()


@pytest.mark.req("REPRO-6", "ENV-9")
@pytest.mark.parametrize("joined", [False, True], ids=["--against F", "--against=F"])
def test_forge_compare_sees_the_other_results_read_only(
    host: Host, *, joined: bool
) -> None:
    """At a fixed place, beside the store; the arguments stay unchanged."""
    other = host.root / "other results"
    other.mkdir()
    option = (f"--against={other}",) if joined else ("--against", str(other))
    started = host.run("compare", "s", *option).container()
    assert started.image == PINS["environment", "arm64"]
    assert started.mounts() == {
        "/forge/repo": str(host.repo.resolve()),
        "/forge/store": str(host.store),
        "/forge/against": str(other.resolve()),
    }
    readonly = [mount for mount in started.values("--mount") if "readonly" in mount]
    assert readonly == [
        f"type=bind,source={other.resolve()},target=/forge/against,readonly"
    ]
    assert started.command[-len(option) - 2 :] == ["compare", "s", *option]


@pytest.mark.req("REPRO-6", "ENV-9")
def test_forge_compare_takes_a_folder_from_where_it_is_started(host: Host) -> None:
    """A relative path is the caller's, not the repo's."""
    (host.root / "elsewhere" / "other").mkdir(parents=True)
    done = subprocess.run(  # noqa: S603 - arguments built by this test
        [*host.shell, str(host.repo / "forge"), "compare", "s", "--against", "other"],
        cwd=host.root / "elsewhere",
        env={"PATH": str(host.bin)},
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    source = (host.root / "elsewhere" / "other").resolve()
    readonly = f"type=bind,source={source},target=/forge/against,readonly"
    assert readonly in container(host.recorded()[0]).values("--mount")


@pytest.mark.req("REPRO-6")
def test_forge_compare_stops_without_the_other_folder(host: Host) -> None:
    """The message names it as it was typed."""
    host.run("compare", "s", "--against", "no/such").stopped(
        "--against isn't a folder: no/such"
    )


@pytest.mark.req("ENV-9")
def test_only_forge_compare_mounts_another_folder(host: Host) -> None:
    """The option means nothing to the script in other commands."""
    started = host.run("plan", "s", "--against", str(host.root)).container()
    assert set(started.mounts()) == {"/forge/repo", "/forge/store"}
