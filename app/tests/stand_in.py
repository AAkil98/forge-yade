# SPDX-License-Identifier: MIT
"""A stand-in for forge, which the app's tests start in its place (§5.1).

It prints what a real forge printed, from tests/examples/, when the test says so.
Its folder holds:

- `asked.jsonl`: what it was started with, for the test to read;
- `plan.json` and `events.jsonl`: what it answers;
- `refusal.txt`, if there is one: why it refuses to plan;
- `go`: as many bytes as lines that it may print;
- `die.txt`, if there is one: what it says as it ends too soon.
"""

from __future__ import annotations

import json
import signal
import sys
import time
from pathlib import Path

STOPPED = 143
PAUSE = 0.01


def main(told: Path, arguments: list[str]) -> int:
    """Answer one command."""
    with (told / "asked.jsonl").open("a", encoding="utf-8") as file:
        asked = {"folder": str(Path.cwd()), "arguments": arguments}
        file.write(json.dumps(asked) + "\n")
    if arguments[0] == "plan":
        if (told / "refusal.txt").exists():
            print((told / "refusal.txt").read_text(encoding="utf-8"), file=sys.stderr)
            return 1
        print((told / "plan.json").read_text(encoding="utf-8"), end="")
        return 0
    return run(told)


def run(told: Path) -> int:
    """Print the events, one by one, until the last or until it's stopped."""
    asked_to_stop = []
    signal.signal(signal.SIGTERM, lambda number, _frame: asked_to_stop.append(number))
    lines = (told / "events.jsonl").read_text(encoding="utf-8").splitlines()
    printed = 0
    while printed < len(lines):
        if (told / "die.txt").exists():
            print((told / "die.txt").read_text(encoding="utf-8"), file=sys.stderr)
            return 1
        allowed = len(lines) if asked_to_stop else (told / "go").stat().st_size
        for line in lines[printed:allowed]:
            print(line, flush=True)
        printed = max(printed, min(allowed, len(lines)))
        time.sleep(PAUSE)
    if asked_to_stop:
        return STOPPED
    return 1 if '"failed"' in "".join(lines) else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), sys.argv[2:]))
