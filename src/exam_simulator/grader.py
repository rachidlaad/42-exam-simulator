"""Grade the latest pushed snapshot, never the student working tree."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from .allowed_functions import validate_submission
from .catalog import get_exercise, get_subject
from .compiler import compile_program, run_program
from .config import exam_config
from .cooldown import apply_failure_cooldown, clear_cooldown, ensure_no_cooldown
from .function_tests import harnesses
from .git_server import GitError, clone_latest_pushed
from .models import Exercise
from .session import load_state, save_state, session_lock
from .traces import event, git, grading
from .workspace import expose_subject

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
    "echo_arg": [([], b"\n"), (["Piscine"], b"Piscine\n")],
    "sign_label": [
        (["-42"], b"negative\n"),
        (["0"], b"zero\n"),
        (["2147483647"], b"positive\n"),
    ],
    "countdown_exam": [([], b"9876543210\n")],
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
    if not assignment.is_dir() or assignment.is_symlink():
        return GradeResult(False, "compilation error")
    if any(
        not (assignment / name).is_file() or (assignment / name).is_symlink()
        for name in exercise.expected_files
    ):
        return GradeResult(False, "compilation error")
    validation = validate_submission(assignment, exercise)
    if not validation.valid:
        return GradeResult(False, validation.reason, detail=validation.symbol)

    if exercise.type == "function":
        return _grade_function(assignment, exercise)
    return _grade_program(assignment, exercise)


def _grade_program(assignment: Path, exercise: Exercise) -> GradeResult:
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
            executed = run_program(
                executable,
                arguments,
                timeout_seconds=exercise.timeout_seconds,
                memory_limit_mb=exercise.memory_limit_mb,
            )
            if executed.timed_out:
                return GradeResult(False, "timeout")
            if executed.returncode:
                return GradeResult(False, "runtime error")
            if executed.stdout != expected_stdout:
                return GradeResult(
                    False,
                    "wrong output",
                    detail=f"arguments={arguments!r}: exact stdout mismatch",
                )
    return GradeResult(True, "accepted")


def _grade_function(assignment: Path, exercise: Exercise) -> GradeResult:
    for index, case in enumerate(harnesses(exercise.id)):
        with tempfile.TemporaryDirectory(prefix="exam-build-") as temporary_name:
            build = Path(temporary_name)
            executable = build / "submission"
            compiled = compile_program(
                assignment,
                exercise.expected_files,
                executable,
                harness_source=case.source,
                linker_flags=case.linker_flags,
            )
            if compiled.timed_out or compiled.returncode:
                return GradeResult(
                    False, "compilation error", detail=f"group: {case.group}"
                )
            executed = run_program(
                executable,
                [],
                timeout_seconds=exercise.timeout_seconds,
                memory_limit_mb=exercise.memory_limit_mb,
            )
            if executed.timed_out:
                return GradeResult(False, "timeout", detail=f"group: {case.group}")
            if executed.returncode < 0 or executed.returncode >= 128:
                return GradeResult(
                    False, "runtime error", detail=f"group: {case.group}"
                )
            if executed.returncode or executed.stdout:
                return GradeResult(
                    False, "wrong output", detail=f"group: {case.group}"
                )
    return GradeResult(True, "accepted")


def grade_pushed(workspace: Path) -> GradeResult:
    with session_lock(workspace):
        state = load_state(workspace)
        if state.finished or not state.current_exercise:
            return GradeResult(False, "runtime error")
        if state.mode == "exam" and _exam_time_expired(state):
            state.finished = True
            state.finished_at = datetime.now(UTC).isoformat()
            save_state(workspace, state)
            event(workspace, "session_finish", reason="time_expired", final_score=state.score)
            return GradeResult(False, "runtime error")
        if state.mode == "exam":
            ensure_no_cooldown(state)
        exercise = get_exercise(state.current_exercise)
        commit: str | None = None
        try:
            with clone_latest_pushed(workspace) as snapshot:
                commit = snapshot.commit
                git(workspace, "commit_graded", commit=commit, exercise=exercise.id)
                result = grade_snapshot(snapshot.path, exercise)
                result = GradeResult(
                    result.accepted, result.reason, snapshot.commit, result.detail
                )
        except GitError:
            result = GradeResult(False, "compilation error")

        now = datetime.now(UTC)
        state.last_graded_commit = commit
        state.last_grading_time = now.isoformat()
        state.attempt_counts[exercise.id] = (
            state.attempt_counts.get(exercise.id, 0) + 1
        )
        grading(
            workspace,
            "grading_result",
            exercise=exercise.id,
            commit=commit,
            reason=result.reason,
            accepted=result.accepted,
        )
        grading(
            workspace,
            "compilation_result",
            exercise=exercise.id,
            commit=commit,
            result="failed" if result.reason == "compilation error" else "passed",
        )
        if result.accepted:
            _accept_exercise(workspace, state, exercise.id)
        else:
            state.consecutive_failures += 1
            delay = apply_failure_cooldown(state, now=now) if state.mode == "exam" else 0
            event(
                workspace,
                "cooldown_applied",
                seconds=delay,
                consecutive_failures=state.consecutive_failures,
            )
        save_state(workspace, state)
        return result


def _accept_exercise(workspace: Path, state, exercise_id: str) -> None:
    clear_cooldown(state)
    if exercise_id not in state.passed_exercises:
        state.passed_exercises.append(exercise_id)
    config = exam_config()
    old_score = state.score
    state.score = int(config["score_progression"][str(state.current_level)])
    event(
        workspace,
        "exercise_pass",
        exercise=exercise_id,
        level=state.current_level,
    )
    event(workspace, "score_change", old=old_score, new=state.score)
    if state.score >= 100 or state.current_level >= len(state.selected_exercises):
        state.current_exercise = ""
        state.finished = True
        state.finished_at = datetime.now(UTC).isoformat()
        event(workspace, "session_finish", reason="score_reached", final_score=state.score)
        return
    state.current_level += 1
    state.current_exercise = state.selected_exercises[state.current_level - 1]
    next_exercise = get_exercise(state.current_exercise)
    expose_subject(workspace, next_exercise, get_subject(next_exercise.id))
    event(
        workspace,
        "exercise_unlocked",
        exercise=next_exercise.id,
        level=state.current_level,
    )


def _exam_time_expired(state) -> bool:
    if not state.duration_seconds:
        return False
    started = datetime.fromisoformat(state.started_at)
    return (datetime.now(UTC) - started).total_seconds() >= state.duration_seconds
