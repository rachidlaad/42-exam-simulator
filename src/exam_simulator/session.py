"""Atomic session persistence."""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .models import SessionState


class SessionError(RuntimeError):
    """Raised when session state cannot be used."""


def utc_now() -> datetime:
    return datetime.now(UTC)


def state_path(workspace: Path) -> Path:
    return workspace / ".exam" / "state.json"


def create_state(
    *, login: str, mode: str = "exam", duration_seconds: int = 10_800
) -> SessionState:
    return SessionState(
        session_id=str(uuid.uuid4()),
        login=login,
        started_at=utc_now().isoformat(),
        duration_seconds=0 if mode == "practice" else duration_seconds,
        mode=mode,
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

