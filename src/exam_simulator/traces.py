"""Append-only JSON-lines trace logs."""

from __future__ import annotations

import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def append_trace(workspace: Path, log_name: str, event: str, **fields: Any) -> None:
    traces = workspace / "traces"
    traces.mkdir(parents=True, exist_ok=True)
    record = {
        "at": datetime.now(UTC).isoformat(),
        "event": event,
        **fields,
    }
    payload = (json.dumps(record, sort_keys=True) + "\n").encode()
    descriptor = os.open(
        traces / log_name,
        os.O_APPEND | os.O_CREAT | os.O_WRONLY,
        0o600,
    )
    try:
        os.write(descriptor, payload)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def event(workspace: Path, name: str, **fields: Any) -> None:
    append_trace(workspace, "events.log", name, **fields)


def grading(workspace: Path, name: str, **fields: Any) -> None:
    append_trace(workspace, "grademe.log", name, **fields)


def git(workspace: Path, name: str, **fields: Any) -> None:
    append_trace(workspace, "git.log", name, **fields)


def grading_results(workspace: Path) -> list[dict[str, Any]]:
    """Read public grading-result records, tolerating partial/corrupt lines."""
    path = workspace / "traces" / "grademe.log"
    if not path.exists():
        return []
    results: list[dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            record = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if (
            isinstance(record, dict)
            and record.get("event") == "grading_result"
            and isinstance(record.get("reason"), str)
        ):
            results.append(record)
    return results
