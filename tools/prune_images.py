#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Delete old image candidates that were never pinned (ENV-12, decision 0005).

Keeps every image whose digest has ever been pinned in env/images.lock on
main, or is pinned in an open pull request. Of the rest, deletes versions
older than --min-age-days, and only those whose tags all start with
"candidate-" (the images workflow's candidates) or "prune-selftest-" (a
self-test's throwaway that a failed run left behind). Without --delete it
only reports what it would delete.

With --self-test DIGEST it first deletes that version, a throwaway the
workflow has just pushed, and checks that it's gone: that proves the token
can delete before anything real is at stake.

Runs in CI on the runner's Python, with GITHUB_TOKEN in the environment.
Standard library only.
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http import HTTPStatus
from pathlib import Path
from typing import Protocol

API = "https://api.github.com"
DIGEST = re.compile(r"@(sha256:[0-9a-f]{64})\s*$")
CANDIDATE_PREFIX = "candidate-"
SELF_TEST_PREFIX = "prune-selftest-"


@dataclass(frozen=True)
class Version:
    """One version of a container package in the registry."""

    package: str
    id: int
    digest: str
    tags: tuple[str, ...]
    created: datetime


@dataclass(frozen=True)
class Verdict:
    """What happens to one version, and why."""

    version: Version
    delete: bool
    reason: str


@dataclass(frozen=True)
class Policy:
    """How old a candidate must be, how many go per run, and whether they go."""

    min_age: timedelta
    max_deletions: int
    delete: bool


class Registry(Protocol):
    """The registry operations the pruning needs."""

    def versions(self, package: str) -> list[Version]:
        """Return every version of a package."""
        ...

    def delete(self, version: Version) -> None:
        """Delete one version."""
        ...


class PruneError(Exception):
    """A safety check failed: nothing is deleted."""


def lock_digests(text: str) -> set[str]:
    """Return the digests named in the text of an images.lock file."""
    return {m.group(1) for line in text.splitlines() if (m := DIGEST.search(line))}


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run git in a repo, and capture its output as text."""
    executable = shutil.which("git")
    if executable is None:
        message = "git is not on the PATH"
        raise PruneError(message)
    return subprocess.run(  # noqa: S603 - fixed arguments, built by this tool
        [executable, "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=check,
    )


def pinned_on_main(repo: Path, ref: str, lock: str = "env/images.lock") -> set[str]:
    """Return every digest in any version of the lock file in ref's history."""
    commits = git(repo, "log", "--format=%H", ref, "--", lock).stdout.split()
    digests: set[str] = set()
    for commit in commits:
        shown = git(repo, "show", f"{commit}:{lock}", check=False)
        if shown.returncode == 0:  # the commit may delete the file
            digests |= lock_digests(shown.stdout)
    return digests


def judge(
    versions: list[Version], keep: set[str], now: datetime, min_age: timedelta
) -> list[Verdict]:
    """Decide, for each version, whether it's deleted, with the reason."""
    verdicts = []
    for version in versions:
        if version.digest in keep:
            verdicts.append(Verdict(version, delete=False, reason="pinned"))
        elif not version.tags or not all(
            tag.startswith((CANDIDATE_PREFIX, SELF_TEST_PREFIX)) for tag in version.tags
        ):
            verdicts.append(Verdict(version, delete=False, reason="not a candidate"))
        elif now - version.created < min_age:
            verdicts.append(Verdict(version, delete=False, reason="too recent"))
        else:
            verdicts.append(
                Verdict(version, delete=True, reason="unpinned candidate, old enough")
            )
    return verdicts


def check_safe(keep: set[str], current: set[str]) -> None:
    """Refuse to go on if the keep list can't be right."""
    if not current:
        message = "the current images.lock names no digests"
        raise PruneError(message)
    if not current <= keep:
        missing = ", ".join(sorted(current - keep))
        message = f"the keep list lacks current pins: {missing}"
        raise PruneError(message)


def self_test(registry: Registry, package: str, digest: str, keep: set[str]) -> str:
    """Delete the throwaway version with this digest, and check it's gone."""
    if digest in keep:
        message = f"the self-test digest {digest} is pinned"
        raise PruneError(message)
    matches = [v for v in registry.versions(package) if v.digest == digest]
    if len(matches) != 1 or not all(
        tag.startswith(SELF_TEST_PREFIX) for tag in matches[0].tags
    ):
        message = f"no single self-test version with digest {digest} in {package}"
        raise PruneError(message)
    registry.delete(matches[0])
    if any(v.digest == digest for v in registry.versions(package)):
        message = f"the self-test version {digest} is still there after deleting"
        raise PruneError(message)
    return f"self-test: deleted and confirmed gone: {package}@{digest}"


def prune(
    registry: Registry,
    packages: list[str],
    keep: set[str],
    now: datetime,
    policy: Policy,
) -> list[str]:
    """Judge every version, delete if asked, and return a Markdown report."""
    verdicts = [
        verdict
        for package in packages
        for verdict in judge(registry.versions(package), keep, now, policy.min_age)
    ]
    to_delete = sorted(
        (v for v in verdicts if v.delete), key=lambda v: v.version.created
    )[: policy.max_deletions]
    report = [
        "| Package | Digest | Tags | Created | Verdict |",
        "|---|---|---|---|---|",
    ]
    for verdict in verdicts:
        v = verdict.version
        if verdict in to_delete:
            action = "deleted" if policy.delete else "would delete"
        elif verdict.delete:
            action = f"over the limit of {policy.max_deletions}, next run"
        else:
            action = "kept"
        report.append(
            f"| {v.package} | `{v.digest[:19]}…` | {', '.join(v.tags) or '-'} "
            f"| {v.created:%Y-%m-%d} | {action}: {verdict.reason} |"
        )
    if policy.delete:
        for verdict in to_delete:
            registry.delete(verdict.version)
    return report


class GitHub:
    """The GitHub API, for one user's container packages and one repo."""

    def __init__(self, owner: str, repo: str, token: str) -> None:
        """Remember who to ask, and how to authenticate."""
        self.owner = owner
        self.repo = repo
        self.token = token

    def request(self, method: str, path: str) -> object:
        """Send one API request, and return its decoded JSON (or None)."""
        req = urllib.request.Request(  # noqa: S310 - the URL is always API's
            API + path,
            method=method,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self.token}",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        with urllib.request.urlopen(req, timeout=60) as response:  # noqa: S310 - same
            body = response.read()
        return json.loads(body) if body else None

    def versions(self, package: str) -> list[Version]:
        """Return every version of a package, from all pages."""
        found: list[Version] = []
        page = 1
        while True:
            batch = self.request(
                "GET",
                f"/users/{self.owner}/packages/container/{package}/versions"
                f"?per_page=100&page={page}",
            )
            if not isinstance(batch, list) or not batch:
                return found
            found += [
                Version(
                    package=package,
                    id=item["id"],
                    digest=item["name"],
                    tags=tuple(item["metadata"]["container"]["tags"]),
                    created=datetime.fromisoformat(item["created_at"]),
                )
                for item in batch
            ]
            page += 1

    def delete(self, version: Version) -> None:
        """Delete one version of a package."""
        self.request(
            "DELETE",
            f"/users/{self.owner}/packages/container/{version.package}"
            f"/versions/{version.id}",
        )

    def pinned_in_open_pulls(self, lock: str = "env/images.lock") -> set[str]:
        """Return the digests in images.lock at the head of each open PR."""
        pulls = self.request("GET", f"/repos/{self.repo}/pulls?state=open&per_page=100")
        digests: set[str] = set()
        for pull in pulls if isinstance(pulls, list) else []:
            ref = f"refs/pull/{pull['number']}/head"
            try:
                content = self.request(
                    "GET", f"/repos/{self.repo}/contents/{lock}?ref={ref}"
                )
            except urllib.error.HTTPError as error:
                if error.code == HTTPStatus.NOT_FOUND:  # no lock on that branch
                    continue
                raise
            if isinstance(content, dict):
                text = base64.b64decode(content["content"]).decode("utf-8")
                digests |= lock_digests(text)
        return digests


def main() -> int:
    """Parse the command line, then self-test and prune."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--owner", required=True, help="the packages' owner")
    parser.add_argument("--repo", required=True, help="owner/name of the repo")
    parser.add_argument("--packages", nargs="+", required=True)
    parser.add_argument("--main-ref", default="origin/main")
    parser.add_argument("--lock", type=Path, default=Path("env/images.lock"))
    parser.add_argument("--min-age-days", type=int, default=30)
    parser.add_argument("--max-deletions", type=int, default=20)
    parser.add_argument("--self-test", metavar="DIGEST")
    parser.add_argument("--self-test-package")
    parser.add_argument("--delete", action="store_true", help="delete, not report")
    args = parser.parse_args()

    github = GitHub(args.owner, args.repo, os.environ["GITHUB_TOKEN"])
    keep = pinned_on_main(Path(), args.main_ref) | github.pinned_in_open_pulls()
    try:
        check_safe(keep, lock_digests(args.lock.read_text(encoding="utf-8")))
        if args.self_test:
            package = args.self_test_package or args.packages[-1]
            print(self_test(github, package, args.self_test, keep))
        policy = Policy(
            min_age=timedelta(days=args.min_age_days),
            max_deletions=args.max_deletions,
            delete=args.delete,
        )
        report = prune(github, args.packages, keep, datetime.now(UTC), policy)
    except PruneError as error:
        print(f"prune_images: {error}; nothing deleted", file=sys.stderr)
        return 1
    mode = "deleting" if args.delete else "dry run"
    print(f"{len(keep)} digests kept as pinned; {mode}")
    print("\n".join(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
