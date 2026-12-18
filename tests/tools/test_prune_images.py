# SPDX-License-Identifier: MIT
"""Tests of the image pruning, tools/prune_images.py (ENV-12)."""

from __future__ import annotations

import shutil
import subprocess
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import prune_images
import pytest
from prune_images import Policy, PruneError, Version

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2027, 3, 1, tzinfo=UTC)
REPO = "ghcr.io/aakil98/forge-yade-environment"


def digest(n: int) -> str:
    """Return a made-up digest, different for each n."""
    return f"sha256:{n:064x}"


def version(n: int, days_old: int, *tags: str) -> Version:
    """Return a made-up registry version."""
    return Version(
        package="forge-yade-environment",
        id=n,
        digest=digest(n),
        tags=tags,
        created=NOW - timedelta(days=days_old),
    )


def lock_line(n: int, arch: str = "amd64") -> str:
    """Return an images.lock line pinning digest n."""
    return f"environment {arch} {REPO}@{digest(n)}\n"


class FakeRegistry:
    """A registry in memory, which records deletions."""

    def __init__(self, versions: list[Version]) -> None:
        """Hold these versions."""
        self.held = list(versions)
        self.deleted: list[int] = []

    def versions(self, package: str) -> list[Version]:
        """Return the versions of a package."""
        return [v for v in self.held if v.package == package]

    def delete(self, v: Version) -> None:
        """Delete one version."""
        self.held.remove(v)
        self.deleted.append(v.id)


def policy(*, delete: bool = True, max_deletions: int = 20) -> Policy:
    """Return the default policy: 30 days, 20 per run."""
    return Policy(
        min_age=timedelta(days=30), max_deletions=max_deletions, delete=delete
    )


def git(repo: Path, *args: str) -> None:
    """Run git in a scratch repo, as a made-up user."""
    executable = shutil.which("git")
    assert executable is not None
    subprocess.run(  # noqa: S603 - fixed arguments, built by this test
        [
            executable,
            *("-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"),
            *args,
        ],
        check=True,
        capture_output=True,
    )


@pytest.mark.req("ENV-12")
def test_lock_digests_reads_every_pin() -> None:
    """Every digest in an images.lock file is found, whatever the image."""
    text = lock_line(1) + lock_line(2, "arm64") + "tex amd64 docker.io/t@" + digest(3)
    assert prune_images.lock_digests(text) == {digest(1), digest(2), digest(3)}


@pytest.mark.req("ENV-12")
def test_a_digest_pinned_once_on_main_is_kept_forever(tmp_path: Path) -> None:
    """A pin replaced long ago is still in the keep list."""
    git(tmp_path, "init", "-q", "-b", "main")
    lock = tmp_path / "env" / "images.lock"
    lock.parent.mkdir()
    for n in (1, 2):
        lock.write_text(lock_line(n), encoding="utf-8")
        git(tmp_path, "add", "env/images.lock")
        git(tmp_path, "commit", "-qm", f"pin {n}")
    keep = prune_images.pinned_on_main(tmp_path, "main")
    assert keep == {digest(1), digest(2)}
    verdicts = prune_images.judge(
        [version(1, 400, "candidate-a-amd64")], keep, NOW, timedelta(days=30)
    )
    assert not verdicts[0].delete


@pytest.mark.req("ENV-12")
def test_only_old_unpinned_candidates_are_deleted() -> None:
    """Pinned, recent and non-candidate versions are kept; old candidates go."""
    registry = FakeRegistry(
        [
            version(1, 90, "candidate-a-amd64"),  # pinned
            version(2, 90, "candidate-b-amd64"),  # old, unpinned: deleted
            version(3, 29, "candidate-c-amd64"),  # too recent
            version(4, 90, "latest"),  # not a candidate
            version(5, 90),  # untagged: not a candidate
            version(6, 90, "candidate-d-amd64", "release"),  # mixed tags
            version(7, 90, "prune-selftest-1"),  # a failed self-test's leftover
            version(8, 2, "prune-selftest-2"),  # a recent one
        ]
    )
    report = prune_images.prune(
        registry, ["forge-yade-environment"], {digest(1)}, NOW, policy()
    )
    assert registry.deleted == [2, 7]
    assert sum("deleted:" in line for line in report) == len(registry.deleted)


@pytest.mark.req("ENV-12")
def test_a_dry_run_deletes_nothing() -> None:
    """Without --delete, old candidates are only reported."""
    registry = FakeRegistry([version(2, 90, "candidate-b-amd64")])
    report = prune_images.prune(
        registry, ["forge-yade-environment"], set(), NOW, policy(delete=False)
    )
    assert registry.deleted == []
    assert any("would delete" in line for line in report)


@pytest.mark.req("ENV-12")
def test_deletions_stop_at_the_limit_oldest_first() -> None:
    """Over the limit, the oldest go first and the rest wait for the next run."""
    registry = FakeRegistry(
        [version(n, 30 + n, f"candidate-{n}-amd64") for n in range(1, 6)]
    )
    report = prune_images.prune(
        registry,
        ["forge-yade-environment"],
        set(),
        NOW,
        policy(max_deletions=2),
    )
    assert registry.deleted == [5, 4]
    waiting = [line for line in report if "next run" in line]
    assert len(waiting) == len(registry.held)


@pytest.mark.req("ENV-12")
def test_a_keep_list_missing_a_current_pin_stops_everything() -> None:
    """If the keep list can't be right, the run stops before deleting."""
    with pytest.raises(PruneError, match="lacks current pins"):
        prune_images.check_safe({digest(1)}, {digest(1), digest(2)})
    with pytest.raises(PruneError, match="names no digests"):
        prune_images.check_safe({digest(1)}, set())


@pytest.mark.req("ENV-12")
def test_the_self_test_deletes_only_its_throwaway() -> None:
    """The self-test deletes its own version, and refuses anything else."""
    registry = FakeRegistry(
        [version(7, 0, "prune-selftest-123"), version(8, 90, "candidate-x-amd64")]
    )
    message = prune_images.self_test(
        registry, "forge-yade-environment", digest(7), set()
    )
    assert registry.deleted == [7]
    assert "confirmed gone" in message
    with pytest.raises(PruneError, match="no single self-test"):
        prune_images.self_test(registry, "forge-yade-environment", digest(8), set())
    with pytest.raises(PruneError, match="is pinned"):
        prune_images.self_test(
            registry, "forge-yade-environment", digest(8), {digest(8)}
        )
    assert registry.deleted == [7]
