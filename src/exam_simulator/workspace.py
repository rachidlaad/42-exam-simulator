"""Exam workspace creation and subject exposure."""

from __future__ import annotations

from pathlib import Path

from .git_server import initialize_git_server
from .models import Exercise
from .session import create_state, save_state


INITIAL_EXERCISE = Exercise(
    id="hello_exam",
    level=1,
    assignment_name="hello_exam",
    expected_files=["hello_exam.c"],
    allowed_functions=["write"],
    type="program",
    subject_file="hello_exam.txt",
    test_module="hello_exam",
)

INITIAL_SUBJECT = """Assignment name  : hello_exam
Expected files   : hello_exam.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a program that displays `Hello Exam!` followed by a newline.
"""


def expose_subject(workspace: Path, exercise: Exercise, text: str) -> Path:
    path = workspace / "subjects" / exercise.subject_file
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")
    return path


def create_workspace(
    workspace: Path,
    *,
    login: str = "exam",
    mode: str = "exam",
    duration_seconds: int = 10_800,
) -> None:
    for name in ("rendu", "subjects", "traces", ".exam"):
        (workspace / name).mkdir(parents=True, exist_ok=True)
    state = create_state(
        login=login, mode=mode, duration_seconds=duration_seconds
    )
    save_state(workspace, state)
    expose_subject(workspace, INITIAL_EXERCISE, INITIAL_SUBJECT)
    initialize_git_server(workspace)
