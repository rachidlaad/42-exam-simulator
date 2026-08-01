"""Atomic session persistence."""

from __future__ import annotations

import json
import fcntl
import os
import tempfile
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Iterator

from .models import SessionState


class SessionError(RuntimeError):
    """Raised when session state cannot be used."""


class SessionLocked(SessionError):
    """Raised when another process owns the grading lock."""


class ExamExpired(SessionError):
    """Raised when a submission arrives after the exam deadline."""


class SessionFinished(SessionError):
    """Raised when grading is requested for an already finished session."""


class SubmissionUnavailable(SessionError):
    """Raised when there is no readable pushed Git snapshot to grade."""


def utc_now() -> datetime:
    return datetime.now(UTC)


def state_path(workspace: Path) -> Path:
    return workspace / ".exam" / "state.json"


def create_state(
    *,
    login: str,
    mode: str = "exam",
    duration_seconds: int = 14_400,
    selected_exercises: list[str] | None = None,
    minimum_level: int = 1,
    time_limit_enabled: bool = True,
    exam_format: str = "standard",
    score_target: int = 100,
    catalog_only: bool = False,
) -> SessionState:
    selected = selected_exercises or ["hello_exam"]
    return SessionState(
        session_id=str(uuid.uuid4()),
        login=login,
        started_at=utc_now().isoformat(),
        duration_seconds=(
            0 if mode == "practice" or not time_limit_enabled else duration_seconds
        ),
        mode=mode,
        exam_format=exam_format,
        catalog_only=catalog_only,
        minimum_level=minimum_level,
        score_target=score_target,
        current_exercise=selected[0],
        selected_exercises=selected,
    )


def load_state(workspace: Path) -> SessionState:
    path = state_path(workspace)
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SessionError(f"No exam session exists at {workspace}") from exc
    except (OSError, json.JSONDecodeError) as exc:
        raise SessionError(f"Cannot read session state: {exc}") from exc
    return SessionState.from_dict(value)


def save_state(workspace: Path, state: SessionState) -> None:
    directory = state_path(workspace).parent
    directory.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=directory, prefix=".state-", suffix=".json"
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(state.to_dict(), stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, state_path(workspace))
    finally:
        temporary.unlink(missing_ok=True)


@contextmanager
def session_lock(workspace: Path) -> Iterator[None]:
    """Acquire the non-blocking exclusive lock used by ``grademe``."""
    directory = workspace / ".exam"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "grademe.lock").open("a+", encoding="utf-8") as stream:
        try:
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SessionLocked("Another grademe process is already running") from exc
        try:
            yield
        finally:
            fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
