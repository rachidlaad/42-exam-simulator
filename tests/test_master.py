from __future__ import annotations

import json
import random
from pathlib import Path

import pytest
from rich.console import Console

import exam_simulator.cli as cli_module
from exam_simulator import __version__
from exam_simulator.catalog import CATALOG, get_exercise
from exam_simulator.config import exam_config
from exam_simulator.function_tests import harnesses
from exam_simulator.final_catalog import final_program_tests, is_final_exercise
from exam_simulator.grader import GradeResult, PROGRAM_TESTS, grade_snapshot
from exam_simulator.session import load_state, save_state
from exam_simulator.scheduler import canonical_exercise_key, select_exercises
from exam_simulator.traces import grading
from exam_simulator.workspace import create_workspace


def test_master_catalog_contains_every_source_exercise() -> None:
    catalog_path = Path(__file__).resolve().parents[1] / "exercises" / "catalog.yml"
    document = json.loads(catalog_path.read_text(encoding="utf-8"))
    source_exercises = [
        item
        for item in document["exercises"]
        if item.get("source_url", "").startswith("http")
    ]
    assert len(source_exercises) == 68
    assert len({item["id"] for item in source_exercises}) == 68
    assert len(CATALOG) == 180
    assert len(list((catalog_path.parent / "subjects").glob("*.txt"))) == 72


def test_every_gradable_exercise_has_a_hidden_grader() -> None:
    gradable = [exercise for exercise in CATALOG if exercise.gradable]
    assert len(gradable) == 169
    for exercise in gradable:
        if exercise.type == "program":
            if is_final_exercise(exercise.id):
                assert final_program_tests(exercise.id)
            else:
                assert exercise.id in PROGRAM_TESTS
                assert PROGRAM_TESTS[exercise.id]
        else:
            assert harnesses(exercise.id)
    assert not get_exercise("brainfuck").gradable
    assert not get_exercise("checkmate").gradable


def test_master_exam_configuration() -> None:
    config = exam_config()
    assert config["duration_seconds"] == 4 * 60 * 60
    assert config["exercises_per_exam"] == 10
    assert config["points_per_exercise"] == 10
    assert len(config["difficulty_plan"]) == 10
    assert config["malloc_exercises_at_end"] == 2
    final = config["final_exam"]
    assert final["duration_seconds"] == 8 * 60 * 60
    assert final["exercises_per_exam"] == 20
    assert len(final["difficulty_plan"]) == 20
    assert final["malloc_exercises_at_end"] == 0


def test_new_exam_has_ten_exercises_and_four_hours(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    state = load_state(workspace)
    assert state.duration_seconds == 14_400
    assert len(state.selected_exercises) == 10
    assert state.current_index == 0
    assert len(list((workspace / "subjects").glob("*.txt"))) == 1


def test_master_version() -> None:
    assert __version__ == "2.1.0"


@pytest.mark.parametrize("minimum_level", [1, 2, 3, 4])
def test_hard_mode_uses_only_requested_level_and_above(
    tmp_path: Path, minimum_level: int
) -> None:
    workspace = tmp_path / f"hard-{minimum_level}" / "exam"
    create_workspace(workspace, minimum_level=minimum_level)
    state = load_state(workspace)
    expected_levels = [
        max(minimum_level, int(level))
        for level in exam_config()["difficulty_plan"]
    ]
    selected = [get_exercise(exercise_id) for exercise_id in state.selected_exercises]
    keys = [canonical_exercise_key(exercise) for exercise in selected]
    assert state.minimum_level == minimum_level
    assert [exercise.level for exercise in selected] == expected_levels
    assert len(keys) == len(set(keys)) == 10
    assert all(exercise.requires_malloc for exercise in selected[-2:])


def test_hard_mode_rejects_an_invalid_minimum(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="between 1 and 4"):
        create_workspace(tmp_path / "exam", minimum_level=5)


def test_timeoff_can_be_combined_with_hard_mode(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(
        workspace,
        minimum_level=3,
        time_limit_enabled=False,
    )
    state = load_state(workspace)
    assert state.duration_seconds == 0
    assert state.minimum_level == 3
    assert all(
        get_exercise(exercise_id).level >= 3
        for exercise_id in state.selected_exercises
    )


def test_header_based_function_reaches_hidden_harness(tmp_path: Path) -> None:
    assignment = tmp_path / "snapshot" / "ft_list_size"
    assignment.mkdir(parents=True)
    (assignment / "ft_list.h").write_text(
        "typedef struct s_list { struct s_list *next; void *data; } t_list;\n",
        encoding="utf-8",
    )
    (assignment / "ft_list_size.c").write_text(
        '#include "ft_list.h"\n'
        "int ft_list_size(t_list *list) { (void)list; return 0; }\n",
        encoding="utf-8",
    )
    result = grade_snapshot(tmp_path / "snapshot", get_exercise("ft_list_size"))
    assert result.reason == "wrong output"


def test_malloc_function_reaches_hidden_harness(tmp_path: Path) -> None:
    assignment = tmp_path / "snapshot" / "ft_range"
    assignment.mkdir(parents=True)
    (assignment / "ft_range.c").write_text(
        "int *ft_range(int start, int end) "
        "{ (void)start; (void)end; return (void *)0; }\n",
        encoding="utf-8",
    )
    result = grade_snapshot(tmp_path / "snapshot", get_exercise("ft_range"))
    assert result.reason == "wrong output"


def test_rev_wstr_reports_every_failed_stress_group(tmp_path: Path) -> None:
    assignment = tmp_path / "snapshot" / "rev_wstr"
    assignment.mkdir(parents=True)
    (assignment / "rev_wstr.c").write_text(
        '#include <unistd.h>\n'
        'int main(void) { write(1, "\\n", 1); return 0; }\n',
        encoding="utf-8",
    )
    result = grade_snapshot(tmp_path / "snapshot", get_exercise("rev_wstr"))
    assert result.reason == "wrong output"
    assert "Hidden stress tests: 5/8 failed" in (result.detail or "")
    assert "two words" in (result.detail or "")
    assert "long-input stress case" in (result.detail or "")


def test_status_summarizes_points_failures_and_history(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    state = load_state(workspace)
    state.score = 10
    state.current_index = 1
    state.current_exercise = "aff_a"
    state.passed_exercises = ["hello_exam"]
    state.attempt_counts = {"hello_exam": 3, "aff_a": 2}
    state.consecutive_failures = 2
    save_state(workspace, state)
    for exercise, reason, accepted in (
        ("hello_exam", "wrong output", False),
        ("hello_exam", "compilation error", False),
        ("hello_exam", "accepted", True),
        ("aff_a", "timeout", False),
        ("aff_a", "wrong output", False),
    ):
        grading(
            workspace,
            "grading_result",
            exercise=exercise,
            reason=reason,
            accepted=accepted,
            commit="test",
            detail=(
                "Hidden stress tests: 1/4 failed\n"
                "- test 2/4: wrong output — missing final newline"
                if exercise == "aff_a" and reason == "wrong output"
                else None
            ),
        )
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    assert cli_module.status_command(["--workspace", str(workspace)]) == 0
    output = capture.export_text()
    assert "Points" in output and "10/100" in output
    assert "Minimum difficulty" in output and "Beginner" in output
    assert "Timer" in output and "enabled" in output
    assert "Exam level" in output and "Level 2 of 10" in output
    assert "Beginner" in output
    assert "Total failed attempts" in output and "4" in output
    assert "wrong output" in output
    assert "compilation error" in output
    assert "timeout" in output
    assert "Most recent failed attempt" in output
    assert "missing final newline" in output
    assert "Previous exercises" in output
    assert "hello_exam" in output
    assert "Attempts" in output and "Failures" in output


def test_scheduler_never_duplicates_or_decreases_difficulty() -> None:
    config = exam_config()
    for seed in range(100):
        selected = select_exercises(
            CATALOG,
            rng=random.Random(seed),
            difficulty_plan=config["difficulty_plan"],
            malloc_exercises_at_end=config["malloc_exercises_at_end"],
        )
        keys = [canonical_exercise_key(exercise) for exercise in selected]
        levels = [exercise.level for exercise in selected]
        assert len(keys) == len(set(keys)) == 10
        assert levels == sorted(levels)
        assert all(exercise.requires_malloc for exercise in selected[-2:])


def test_hard_level_four_always_reserves_malloc_tail() -> None:
    config = exam_config()
    plan = [4] * int(config["exercises_per_exam"])
    for seed in range(500):
        selected = select_exercises(
            CATALOG,
            rng=random.Random(seed),
            difficulty_plan=plan,
            malloc_exercises_at_end=2,
        )
        assert len({canonical_exercise_key(item) for item in selected}) == 10
        assert all(item.level == 4 for item in selected)
        assert all(item.requires_malloc for item in selected[-2:])


def test_scheduler_rejects_a_decreasing_difficulty_plan() -> None:
    with pytest.raises(ValueError, match="never decrease"):
        select_exercises(CATALOG, difficulty_plan=[1, 3, 2, 4])


def test_grademe_prints_safe_failure_detail_in_exam_mode(
    tmp_path: Path, monkeypatch
) -> None:
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    monkeypatch.setattr(
        cli_module,
        "grade_pushed",
        lambda workspace: GradeResult(
            False,
            "wrong output",
            detail=(
                "Hidden stress tests: 1/3 failed\n"
                "- test 2/3: wrong output — missing final newline"
            ),
        ),
        raising=False,
    )
    assert cli_module.grademe(["--workspace", str(tmp_path / "exam")]) == 1
    output = capture.export_text()
    assert "NOT ACCEPTED (wrong output)" in output
    assert "Failure diagnostics" in output
    assert "test 2/3" in output
    assert "missing final newline" in output


def test_examshell_hard_creates_a_filtered_session(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    monkeypatch.setattr("builtins.input", lambda prompt: "exam")
    monkeypatch.setattr(cli_module.getpass, "getpass", lambda prompt: "exam")
    assert (
        cli_module.examshell(
            ["--workspace", str(workspace), "-hard", "3"]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.minimum_level == 3
    assert all(
        get_exercise(exercise_id).level >= 3
        for exercise_id in state.selected_exercises
    )


def test_examshell_hard_does_not_replace_an_existing_session(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    original = load_state(workspace)
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    monkeypatch.setattr("builtins.input", lambda prompt: "exam")
    monkeypatch.setattr(cli_module.getpass, "getpass", lambda prompt: "exam")
    assert (
        cli_module.examshell(
            ["--workspace", str(workspace), "-hard", "3"]
        )
        == 2
    )
    current = load_state(workspace)
    assert current.session_id == original.session_id
    assert current.minimum_level == 1
    assert "was not overwritten" in capture.export_text()


def test_examshell_timeoff_disables_an_existing_timer(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    original = load_state(workspace)
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    monkeypatch.setattr("builtins.input", lambda prompt: "exam")
    monkeypatch.setattr(cli_module.getpass, "getpass", lambda prompt: "exam")
    assert (
        cli_module.examshell(
            ["--workspace", str(workspace), "-timeoff"]
        )
        == 0
    )
    current = load_state(workspace)
    assert current.session_id == original.session_id
    assert current.duration_seconds == 0
    output = capture.export_text()
    assert "Timer: disabled" in output
    assert "Remaining time: unlimited" in output
