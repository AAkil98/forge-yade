# SPDX-License-Identifier: MIT
"""forge's commands, run as anyone could type them (APP-1, APP-29).

docs/interfaces/commands.md says what the app may rely on.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from forge_app.errors import CantOpenError

PROGRAM = "./forge"

SETTINGS = "forge.local.env"
"""Where forge is told which folder holds the simulations (host.md, §1)."""


class Command:
    """A command under way. It goes on if the app closes or crashes (APP-31).

    So it's in a session of its own, and what it prints goes into two files: a
    pipe would break with the app.
    """

    def __init__(self, line: tuple[str, ...], folder: Path) -> None:
        """Start it in a folder."""
        self._kept = Path(tempfile.mkdtemp(prefix="forge-app-"))
        self._output = self._kept / "output.txt"
        self.errors = self._kept / "errors.txt"
        """What it said went wrong."""
        self._read = 0
        with self._output.open("wb") as output, self.errors.open("wb") as errors:
            try:
                self._process = subprocess.Popen(  # noqa: S603 - forge itself, with a study's name that forge checks
                    line,
                    cwd=folder,
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=errors,
                    start_new_session=True,
                )
            except OSError as error:
                raise CantOpenError(
                    what=f"forge can't be started: {error}.",
                    means="Nothing was started, and no file is affected.",
                    then=f"Look whether {folder} still holds forge.",
                ) from error

    def ended(self) -> int | None:
        """Return its exit code, or None while it goes on."""
        return self._process.poll()

    def output(self) -> str:
        """Return all that it has answered."""
        return self._output.read_text(encoding="utf-8")

    def new_lines(self) -> list[str]:
        """Return the whole lines that it has answered since the last time."""
        with self._output.open("rb") as file:
            file.seek(self._read)
            found = file.read()
        whole = found[: found.rfind(b"\n") + 1]
        self._read += len(whole)
        return whole.decode("utf-8").splitlines()

    def problem(self) -> str:
        """Return what it said went wrong, in forge's words or Docker's."""
        said = self.errors.read_text(encoding="utf-8", errors="replace")
        lines = [line.removeprefix("forge: ").strip() for line in said.splitlines()]
        return "\n".join(line for line in lines if line) or "It didn't say why."

    def stop(self) -> None:
        """Ask it to stop, as Ctrl-C does."""
        self._process.terminate()

    def forget(self) -> None:
        """Delete what it printed."""
        shutil.rmtree(self._kept, ignore_errors=True)


@dataclass(frozen=True)
class StudyFile:
    """A study that can be started."""

    name: str
    question: str


@dataclass(frozen=True)
class Forge:
    """The folder that holds forge, its studies and its kinds of test."""

    folder: Path
    program: tuple[str, ...] = (PROGRAM,)
    """What starts it. The tests have a stand-in."""

    @property
    def tests(self) -> Path:
        """The folder with a folder for each kind of test."""
        return self.folder / "catalog" / "tests"

    @property
    def can_start(self) -> bool:
        """Whether the app starts studies here: not on Windows yet (decision 0034)."""
        return os.name != "nt"

    def runs(self) -> Path:
        """Return the data store's folder of simulations."""
        settings = self.folder / SETTINGS
        lines = settings.read_text("utf-8").splitlines() if settings.is_file() else []
        for line in lines:
            name, _, value = line.partition("=")
            if name == "FORGE_DATA_STORE":
                return Path(value) / "runs"
        raise CantOpenError(
            what=f"{SETTINGS} doesn't say where the simulations are kept.",
            means="Nothing was started, and no file is affected.",
            then="Set FORGE_DATA_STORE in it, as forge's README says.",
        )

    def studies(self) -> list[StudyFile]:
        """List the studies, by name. forge checks the rest of their files."""
        found = []
        for path in sorted((self.folder / "studies").glob("*/study.toml")):
            try:
                about = tomllib.loads(path.read_text(encoding="utf-8"))
                question = str(about["study"]["question"])
            except (OSError, ValueError, KeyError, TypeError):
                question = "Its file can't be read."
            found.append(StudyFile(path.parent.name, question))
        return found

    def start(self, *arguments: str) -> Command:
        """Start one of forge's commands."""
        return Command((*self.program, *arguments), self.folder)

    def typed(self, *arguments: str) -> str:
        """Return what one would type to do the same (APP-1)."""
        return f"cd {shlex.quote(str(self.folder))}\n" + shlex.join(
            (PROGRAM, *arguments)
        )


def read_answer(text: str, known: str) -> dict[str, Any]:
    """Read one of forge's answers, if it's in a format that we know."""
    reason: Exception | None = None
    version = None
    try:
        found: dict[str, Any] = json.loads(text)
        version = found["format"]
    except (ValueError, KeyError, TypeError) as error:
        reason = error
    if version != known:
        raise CantOpenError(
            what=f"This app can't read forge's answer: it says {version!r}, and the"
            f" app reads {known}.",
            means="No simulation is affected.",
            then="The app and forge come together: get them both from the same place.",
        ) from reason
    return found
