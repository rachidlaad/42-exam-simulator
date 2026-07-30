"""Local bare Git remote and pushed-commit access."""

from __future__ import annotations

import subprocess
import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Sequence

from .config import runtime_temp_root

class GitError(RuntimeError):
    """Raised for a failed Git operation."""


@dataclass(frozen=True)
class PushedSnapshot:
    path: Path
    commit: str


def run_git(
    arguments: Sequence[str], *, cwd: Path | None = None
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        ["git", *arguments],
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=30,
        check=False,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise GitError(detail or f"git {' '.join(arguments)} failed")
    return result


def initialize_git_server(workspace: Path) -> None:
    """Create the bare grading remote and its student-side working repository."""
    remote = workspace / ".server" / "rendu.git"
    rendu = workspace / "rendu"
    remote.parent.mkdir(parents=True, exist_ok=True)
    if not remote.exists():
        run_git(["init", "--bare", "--initial-branch=main", str(remote)])
    if not (rendu / ".git").exists():
        run_git(["init", "--initial-branch=main"], cwd=rendu)
    remotes = run_git(["remote"], cwd=rendu).stdout.split()
    if "origin" not in remotes:
        run_git(["remote", "add", "origin", str(remote.resolve())], cwd=rendu)


def latest_pushed_commit(workspace: Path) -> str | None:
    remote = workspace / ".server" / "rendu.git"
    if not remote.is_dir():
        return None
    try:
        return run_git(
            ["--git-dir", str(remote), "rev-parse", "refs/heads/main"]
        ).stdout.strip()
    except GitError:
        return None


@contextmanager
def clone_latest_pushed(workspace: Path) -> Iterator[PushedSnapshot]:
    """Yield a temporary clone of the remote's latest pushed commit."""
    remote = workspace / ".server" / "rendu.git"
    if not remote.is_dir():
        raise GitError("The grading remote does not exist")
    with tempfile.TemporaryDirectory(
        prefix="exam-pushed-", dir=runtime_temp_root()
    ) as temporary_name:
        clone = Path(temporary_name) / "rendu"
        run_git(["clone", "--quiet", str(remote), str(clone)])
        try:
            commit = run_git(["rev-parse", "HEAD"], cwd=clone).stdout.strip()
        except GitError as exc:
            raise GitError("No pushed commit exists") from exc
        yield PushedSnapshot(path=clone, commit=commit)
