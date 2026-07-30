"""Non-blocking failed-attempt cooldowns."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta

from .config import cooldown_config
from .models import SessionState


class CooldownActive(RuntimeError):
    def __init__(self, seconds: int) -> None:
        self.seconds = seconds
        super().__init__(f"Cooldown active for {seconds} seconds")


def remaining_cooldown(
    state: SessionState, *, now: datetime | None = None
) -> int:
    if not state.cooldown_until:
        return 0
    current = now or datetime.now(UTC)
    expiration = datetime.fromisoformat(state.cooldown_until)
    return max(0, math.ceil((expiration - current).total_seconds()))


def ensure_no_cooldown(
    state: SessionState, *, now: datetime | None = None
) -> None:
    seconds = remaining_cooldown(state, now=now)
    if seconds:
        raise CooldownActive(seconds)


def apply_failure_cooldown(
    state: SessionState, *, now: datetime | None = None
) -> int:
    current = now or datetime.now(UTC)
    delays = [int(value) for value in cooldown_config()["failure_delays"]]
    index = min(max(state.consecutive_failures - 1, 0), len(delays) - 1)
    delay = delays[index]
    state.cooldown_until = (
        (current + timedelta(seconds=delay)).isoformat() if delay else None
    )
    return delay


def clear_cooldown(state: SessionState) -> None:
    state.consecutive_failures = 0
    state.cooldown_until = None

