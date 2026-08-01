"""Persistent data models."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class Exercise:
    id: str
    level: int
    assignment_name: str
    expected_files: list[str]
    allowed_functions: list[str]
    type: str
    subject_file: str
    timeout_seconds: float = 2.0
    memory_limit_mb: int = 64
    requires_malloc: bool = False
    test_module: str = ""
    gradable: bool = True
    exam_format: str = "standard"
    family: str = ""
    category: str = "general"

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "Exercise":
        fields = {
            key: value[key]
            for key in cls.__dataclass_fields__
            if key in value
        }
        return cls(**fields)


@dataclass
class SessionState:
    session_id: str
    login: str
    started_at: str
    duration_seconds: int
    mode: str
    exam_format: str = "standard"
    catalog_only: bool = False
    minimum_level: int = 1
    score_target: int = 100
    score: int = 0
    current_index: int = 0
    current_level: int = 1
    current_exercise: str = "hello_exam"
    selected_exercises: list[str] = field(default_factory=lambda: ["hello_exam"])
    passed_exercises: list[str] = field(default_factory=list)
    attempt_counts: dict[str, int] = field(default_factory=dict)
    consecutive_failures: int = 0
    last_grading_time: str | None = None
    cooldown_until: str | None = None
    finished: bool = False
    finished_at: str | None = None
    last_graded_commit: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "SessionState":
        fields = {
            key: value[key]
            for key in cls.__dataclass_fields__
            if key in value
        }
        return cls(**fields)
