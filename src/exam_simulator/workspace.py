"""Exam workspace creation and subject exposure."""

from __future__ import annotations

from pathlib import Path

from .catalog import CATALOG, get_exercise, get_subject
from .config import exam_config
from .git_server import initialize_git_server
from .models import Exercise
from .scheduler import select_exercises
from .session import create_state, save_state
from .traces import event


INITIAL_EXERCISE = get_exercise("hello_exam")
INITIAL_SUBJECT = get_subject("hello_exam")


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
    duration_seconds: int = 14_400,
) -> None:
    for name in ("rendu", "subjects", "traces", ".exam"):
        (workspace / name).mkdir(parents=True, exist_ok=True)
    config = exam_config()
    selected = select_exercises(
        CATALOG,
        difficulty_plan=[int(level) for level in config["difficulty_plan"]],
        malloc_exercises_at_end=int(config.get("malloc_exercises_at_end", 0)),
    )
    configured_duration = int(config.get("duration_seconds", duration_seconds))
    state = create_state(
        login=login,
        mode=mode,
        duration_seconds=configured_duration,
        selected_exercises=[exercise.id for exercise in selected],
    )
    state.current_level = selected[0].level
    save_state(workspace, state)
    if mode == "practice":
        for exercise in CATALOG:
            expose_subject(workspace, exercise, get_subject(exercise.id))
    else:
        active = get_exercise(state.current_exercise)
        expose_subject(workspace, active, get_subject(active.id))
    initialize_git_server(workspace)
    event(
        workspace,
        "session_start",
        session_id=state.session_id,
        login=state.login,
        mode=state.mode,
    )
    for exercise in selected:
        event(
            workspace,
            "exercise_selected",
            exercise=exercise.id,
            level=exercise.level,
        )
