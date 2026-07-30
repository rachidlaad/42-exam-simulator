"""Grade the latest pushed snapshot, never the student working tree."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from .compiler import compile_program, run_limited
from .git_server import GitError, clone_latest_pushed
from .models import Exercise
from .session import load_state, save_state
from .workspace import INITIAL_EXERCISE

ALLOWED_REASONS = {
    "compilation error",
    "forbidden function",
    "wrong output",
    "timeout",
    "runtime error",
    "accepted",
}

PROGRAM_TESTS: dict[str, list[tuple[list[str], bytes]]] = {
    "hello_exam": [([], b"Hello Exam!\n")],
}


@dataclass(frozen=True)
class GradeResult:
    accepted: bool
    reason: str
    commit: str | None = None
    detail: str | None = None

    def __post_init__(self) -> None:
        if self.reason not in ALLOWED_REASONS:
            raise ValueError(f"Unsupported public grading reason: {self.reason}")


def grade_snapshot(snapshot: Path, exercise: Exercise) -> GradeResult:
    assignment = snapshot / exercise.assignment_name
    if not assignment.is_dir():
        return GradeResult(False, "compilation error")
    if any(not (assignment / name).is_file() for name in exercise.expected_files):
        return GradeResult(False, "compilation error")

    with tempfile.TemporaryDirectory(prefix="exam-build-") as temporary_name:
        build = Path(temporary_name)
        executable = build / "submission"
        compiled = compile_program(
            assignment,
            exercise.expected_files,
            executable,
            memory_limit_mb=max(256, exercise.memory_limit_mb * 4),
        )
        if compiled.timed_out or compiled.returncode:
            return GradeResult(False, "compilation error")

        for arguments, expected_stdout in PROGRAM_TESTS.get(exercise.id, []):
            executed = run_limited(
                [str(executable), *arguments],
                cwd=build,
                timeout_seconds=exercise.timeout_seconds,
                memory_limit_mb=exercise.memory_limit_mb,
            )
            if executed.timed_out:
                return GradeResult(False, "timeout")
            if executed.returncode:
                return GradeResult(False, "runtime error")
            if executed.stdout != expected_stdout:
                return GradeResult(False, "wrong output")
    return GradeResult(True, "accepted")


def grade_pushed(workspace: Path) -> GradeResult:
    state = load_state(workspace)
    exercise = INITIAL_EXERCISE
    if state.current_exercise != exercise.id:
        return GradeResult(False, "compilation error")
    try:
        with clone_latest_pushed(workspace) as snapshot:
            result = grade_snapshot(snapshot.path, exercise)
            result = GradeResult(
                result.accepted, result.reason, snapshot.commit, result.detail
            )
    except GitError:
        return GradeResult(False, "compilation error")
    state.last_graded_commit = result.commit
    state.attempt_counts[exercise.id] = state.attempt_counts.get(exercise.id, 0) + 1
    save_state(workspace, state)
    return result

