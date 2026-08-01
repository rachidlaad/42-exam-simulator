"""Exam workspace creation and subject exposure."""

from __future__ import annotations

from pathlib import Path

from .catalog import CATALOG, get_exercise, get_subject
from .config import exam_format_config, points_for_level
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
    minimum_level: int = 1,
    time_limit_enabled: bool = True,
    exam_format: str = "standard",
    catalog_only: bool = False,
) -> None:
    allowed_levels = (
        {1, 2, 3, 4}
        if exam_format == "standard"
        else {3, 4}
        if catalog_only
        else {3, 4, 5, 6}
    )
    if minimum_level not in allowed_levels:
        lower, upper = min(allowed_levels), max(allowed_levels)
        raise ValueError(
            f"Minimum difficulty level must be between {lower} and {upper}"
        )
    for name in ("rendu", "subjects", "traces", ".exam"):
        (workspace / name).mkdir(parents=True, exist_ok=True)
    config = exam_format_config(exam_format)
    raw_plan = (
        config["catalog_only_difficulty_plan"]
        if catalog_only and exam_format == "final"
        else config["difficulty_plan"]
    )
    difficulty_plan = [max(minimum_level, int(level)) for level in raw_plan]
    selection_format = "standard" if catalog_only else exam_format
    selected = select_exercises(
        CATALOG,
        difficulty_plan=difficulty_plan,
        malloc_exercises_at_end=int(config.get("malloc_exercises_at_end", 0)),
        exam_format=selection_format,
        unique_families=(
            True
            if catalog_only and exam_format == "final"
            else bool(config.get("unique_families", False))
        ),
        max_per_category=(
            int(config["max_per_category"])
            if not catalog_only and config.get("max_per_category") is not None
            else None
        ),
    )
    configured_duration = int(config.get("duration_seconds", duration_seconds))
    state = create_state(
        login=login,
        mode=mode,
        duration_seconds=configured_duration,
        selected_exercises=[exercise.id for exercise in selected],
        minimum_level=minimum_level,
        time_limit_enabled=time_limit_enabled,
        exam_format=exam_format,
        catalog_only=catalog_only,
        score_target=sum(
            points_for_level(exam_format, exercise.level) for exercise in selected
        ),
    )
    state.current_level = selected[0].level
    save_state(workspace, state)
    if mode == "practice":
        for exercise in CATALOG:
            if (
                exercise.exam_format == selection_format
                and exercise.level >= minimum_level
            ):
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
        exam_format=state.exam_format,
        catalog_only=state.catalog_only,
        minimum_level=state.minimum_level,
        timer="enabled" if state.duration_seconds else "disabled",
    )
    for exercise in selected:
        event(
            workspace,
            "exercise_selected",
            exercise=exercise.id,
            level=exercise.level,
            family=exercise.family,
            category=exercise.category,
        )
