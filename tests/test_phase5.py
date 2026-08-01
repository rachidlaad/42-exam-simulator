from __future__ import annotations

from pathlib import Path

from exam_simulator.catalog import CATALOG, get_exercise
from exam_simulator.config import exam_config
from exam_simulator.function_tests import harnesses
from exam_simulator.grader import grade_pushed, grade_snapshot
from exam_simulator.scheduler import select_exercises
from exam_simulator.scheduler import canonical_exercise_key
from exam_simulator.session import load_state
from exam_simulator.workspace import create_workspace

from .test_phase2 import submit


def test_malloc_exercises_are_placed_at_end() -> None:
    config = exam_config()
    selected = select_exercises(
        CATALOG,
        difficulty_plan=config["difficulty_plan"],
        malloc_exercises_at_end=2,
    )
    assert len(selected) == 10
    assert [exercise.level for exercise in selected] == config["difficulty_plan"]
    assert all(exercise.requires_malloc for exercise in selected[-2:])
    assert len({exercise.id for exercise in selected}) == 10
    assert len({canonical_exercise_key(exercise) for exercise in selected}) == 10
    assert [exercise.level for exercise in selected] == sorted(
        exercise.level for exercise in selected
    )


def test_practice_mode_exposes_all_subjects(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, mode="practice")
    exposed = {path.name for path in (workspace / "subjects").glob("*.txt")}
    assert exposed == {
        exercise.subject_file
        for exercise in CATALOG
        if exercise.exam_format == "standard"
    }
    assert load_state(workspace).duration_seconds == 0


def test_hard_practice_mode_hides_lower_level_subjects(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, mode="practice", minimum_level=3)
    exposed = {path.name for path in (workspace / "subjects").glob("*.txt")}
    assert exposed == {
        exercise.subject_file
        for exercise in CATALOG
        if exercise.exam_format == "standard" and exercise.level >= 3
    }
    assert load_state(workspace).minimum_level == 3


def test_function_harnesses_cover_malloc_failure() -> None:
    groups = {case.group for case in harnesses("ft_strdup")}
    assert "malloc failure" in groups
    assert len(groups) > 1


def test_hidden_harness_never_appears_in_rendu(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, mode="practice")
    state = load_state(workspace)
    state.current_exercise = "ft_strdup"
    from exam_simulator.session import save_state

    save_state(workspace, state)
    wrong = "char *ft_strdup(char *src) { (void)src; return (void *)0; }\n"
    submit(
        workspace / "rendu",
        wrong,
        folder="ft_strdup",
        filename="ft_strdup.c",
    )
    result = grade_pushed(workspace)
    assert not result.accepted
    assert not list((workspace / "rendu").rglob("main.c"))
    assert not list((workspace / "rendu").rglob("*harness*"))


def test_timeout_detection(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot"
    assignment = snapshot / "hello_exam"
    assignment.mkdir(parents=True)
    (assignment / "hello_exam.c").write_text(
        "int main(void) { while (1) {} }\n", encoding="utf-8"
    )
    result = grade_snapshot(snapshot, get_exercise("hello_exam"))
    assert result.reason == "timeout"
    assert "test 1/1" in (result.detail or "")
    assert "exceeded 2s limit" in (result.detail or "")


def test_crash_detection(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot"
    assignment = snapshot / "hello_exam"
    assignment.mkdir(parents=True)
    (assignment / "hello_exam.c").write_text(
        "int main(void) { *(volatile int *)0 = 1; return 0; }\n",
        encoding="utf-8",
    )
    result = grade_snapshot(snapshot, get_exercise("hello_exam"))
    assert result.reason == "runtime error"
    assert "SIGSEGV" in (result.detail or "")


def test_symlinked_submission_is_rejected(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot"
    assignment = snapshot / "hello_exam"
    assignment.mkdir(parents=True)
    target = tmp_path / "outside.c"
    target.write_text("int main(void) { return 0; }\n")
    (assignment / "hello_exam.c").symlink_to(target)
    assert grade_snapshot(snapshot, get_exercise("hello_exam")).reason == "compilation error"


def test_compiler_diagnostics_name_the_student_file(tmp_path: Path) -> None:
    snapshot = tmp_path / "snapshot"
    assignment = snapshot / "hello_exam"
    assignment.mkdir(parents=True)
    (assignment / "hello_exam.c").write_text("this is not C\n", encoding="utf-8")
    result = grade_snapshot(snapshot, get_exercise("hello_exam"))
    assert result.reason == "compilation error"
    assert "hello_exam.c" in (result.detail or "")
    assert "/input/source.c" not in (result.detail or "")
