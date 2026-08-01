from __future__ import annotations

import random
from collections import Counter
from pathlib import Path

from rich.console import Console

import exam_simulator.cli as cli_module
from exam_simulator.catalog import CATALOG, get_exercise, get_subject
from exam_simulator.config import exam_format_config, points_for_level
from exam_simulator.final_catalog import final_program_tests
from exam_simulator.grader import _accept_exercise, grade_snapshot
from exam_simulator.scheduler import select_exercises
from exam_simulator.session import load_state, save_state
from exam_simulator.workspace import create_workspace


def test_final_catalog_has_108_new_graded_exercises() -> None:
    final = [exercise for exercise in CATALOG if exercise.exam_format == "final"]
    assert len(final) == 108
    assert Counter(exercise.level for exercise in final) == {
        3: 27,
        4: 27,
        5: 27,
        6: 27,
    }
    assert len({exercise.family for exercise in final}) == 27
    original_palette = {"write", "malloc", "free", "atoi", "printf", "exit"}
    profiles = {tuple(exercise.allowed_functions) for exercise in final}
    assert len(profiles) == 7
    assert all(set(exercise.allowed_functions) <= original_palette for exercise in final)
    assert all(
        exercise.requires_malloc == ("malloc" in exercise.allowed_functions)
        for exercise in final
    )
    assert any(exercise.requires_malloc for exercise in final)
    assert any(not exercise.requires_malloc for exercise in final)
    assert all(len(final_program_tests(exercise.id)) == 6 for exercise in final)
    assert all("Pressure constraints" in get_subject(exercise.id) for exercise in final)


def test_final_schedule_is_intense_monotonic_and_diverse() -> None:
    config = exam_format_config("final")
    schedules: set[tuple[str, ...]] = set()
    malloc_outside_tail = False
    non_malloc_tail = False
    for seed in range(250):
        selected = select_exercises(
            CATALOG,
            rng=random.Random(seed),
            difficulty_plan=config["difficulty_plan"],
            exam_format="final",
            unique_families=True,
            max_per_category=config["max_per_category"],
        )
        assert len(selected) == 20
        assert [exercise.level for exercise in selected] == config["difficulty_plan"]
        assert len({exercise.id for exercise in selected}) == 20
        assert len({exercise.family for exercise in selected}) == 20
        assert max(Counter(exercise.category for exercise in selected).values()) <= 4
        assert any(exercise.requires_malloc for exercise in selected)
        assert any(not exercise.requires_malloc for exercise in selected)
        schedules.add(tuple(exercise.id for exercise in selected))
        malloc_outside_tail |= any(item.requires_malloc for item in selected[:-2])
        non_malloc_tail |= any(not item.requires_malloc for item in selected[-2:])
    assert len(schedules) == 250
    assert malloc_outside_tail
    assert non_malloc_tail


def test_final_workspace_has_eight_hours_twenty_exercises_and_100_points(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, exam_format="final", minimum_level=3)
    state = load_state(workspace)
    selected = [get_exercise(item) for item in state.selected_exercises]
    assert state.exam_format == "final"
    assert state.duration_seconds == 8 * 60 * 60
    assert len(selected) == 20
    assert state.score_target == 100
    assert sum(points_for_level("final", item.level) for item in selected) == 100
    assert len(list((workspace / "subjects").glob("*.txt"))) == 1


def test_final_scoring_uses_difficulty_points(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, exam_format="final", minimum_level=3)
    state = load_state(workspace)
    increments: list[int] = []
    for exercise_id in list(state.selected_exercises):
        before = state.score
        _accept_exercise(workspace, state, exercise_id)
        increments.append(state.score - before)
    assert increments == [4] * 5 + [5] * 10 + [6] * 5
    assert state.score == state.score_target == 100
    assert state.finished


def test_final_hidden_grader_accepts_a_general_solution(tmp_path: Path) -> None:
    exercise = get_exercise("final_bigint_compare_l6")
    assignment = tmp_path / exercise.assignment_name
    assignment.mkdir()
    (assignment / exercise.expected_files[0]).write_text(
        "long write(int, const void *, unsigned long);\n"
        "static int len(char *s){int n=0;while(s[n])n++;return n;}\n"
        "int main(int ac,char **av){int a,b,i=0,r=0;char *x,*y;\n"
        'if(ac!=3){write(1,"\\n",1);return 0;}\n'
        "x=av[1];y=av[2];\n"
        "while(*x=='0'&&x[1]){x++;}while(*y=='0'&&y[1]){y++;}\n"
        "a=len(x);b=len(y);\n"
        "if(a<b){r=-1;}else if(a>b){r=1;}else{\n"
        "while(i<a&&x[i]==y[i]){i++;}}\n"
        "if(!r&&i<a){r=x[i]<y[i]?-1:1;}\n"
        'if(r<0){write(1,"-1\\n",3);}else if(r>0){write(1,"1\\n",2);}\n'
        'else{write(1,"0\\n",2);}return 0;}\n',
        encoding="utf-8",
    )
    result = grade_snapshot(tmp_path, exercise)
    assert result.accepted


def test_exact_final_hard_command_starts_final_exam(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    monkeypatch.setattr("builtins.input", lambda prompt: "exam")
    monkeypatch.setattr(cli_module.getpass, "getpass", lambda prompt: "exam")
    assert (
        cli_module.examshell(
            ["--workspace", str(workspace), "-final", "-hard"]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.exam_format == "final"
    assert state.minimum_level == 3
    assert len(state.selected_exercises) == 20
    assert state.duration_seconds == 28_800
    output = capture.export_text()
    assert "Format: final" in output
    assert "Score: 0/100" in output
    assert "Exam level: 1/20" in output
    assert "Remaining time: 08:00:00" in output or "Remaining time: 07:59:" in output


def test_status_reports_final_format_and_weighted_history(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, exam_format="final", minimum_level=3)
    state = load_state(workspace)
    first = state.selected_exercises[0]
    state.passed_exercises = [first]
    state.score = 4
    state.current_index = 1
    state.current_exercise = state.selected_exercises[1]
    save_state(workspace, state)
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    assert cli_module.status_command(["--workspace", str(workspace)]) == 0
    output = capture.export_text()
    assert "Format" in output and "final" in output
    assert "Points" in output and "4/100" in output
    assert "20 exercises" in output
    assert first in output


def test_reset_can_replace_standard_exam_with_final_hard(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    assert (
        cli_module.reset_command(
            ["--workspace", str(workspace), "-final", "-hard", "--yes"]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.exam_format == "final"
    assert state.minimum_level == 3
    assert state.duration_seconds == 28_800
    assert len(state.selected_exercises) == 20
    assert "Fresh final exam session" in capture.export_text()


def test_catalog_only_final_uses_twenty_original_exercises(
    tmp_path: Path,
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(
        workspace,
        exam_format="final",
        minimum_level=3,
        catalog_only=True,
    )
    state = load_state(workspace)
    selected = [get_exercise(item) for item in state.selected_exercises]
    assert state.exam_format == "final"
    assert state.catalog_only
    assert state.duration_seconds == 28_800
    assert state.score_target == 100
    assert len(selected) == 20
    assert len({item.id for item in selected}) == 20
    assert all(item.exam_format == "standard" for item in selected)
    assert all(item.level == 4 for item in selected)
    assert not any(item.id.startswith("final_") for item in selected)


def test_catalog_only_final_selection_is_random() -> None:
    config = exam_format_config("final")
    schedules = {
        tuple(
            item.id
            for item in select_exercises(
                CATALOG,
                rng=random.Random(seed),
                difficulty_plan=config["catalog_only_difficulty_plan"],
                exam_format="standard",
                unique_families=True,
            )
        )
        for seed in range(50)
    }
    assert len(schedules) == 50


def test_exact_catalog_only_final_command(tmp_path: Path, monkeypatch) -> None:
    workspace = tmp_path / "exam"
    capture = Console(record=True, width=120)
    monkeypatch.setattr(cli_module, "console", capture)
    monkeypatch.setattr("builtins.input", lambda prompt: "exam")
    monkeypatch.setattr(cli_module.getpass, "getpass", lambda prompt: "exam")
    assert (
        cli_module.examshell(
            [
                "--workspace",
                str(workspace),
                "-final",
                "-hard",
                "-onlycatalog",
            ]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.catalog_only
    assert len(state.selected_exercises) == 20
    output = capture.export_text()
    assert "Exercise pool: original catalog" in output
    assert "Score: 0/100" in output


def test_catalog_only_final_scores_five_points_each(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(
        workspace,
        exam_format="final",
        minimum_level=3,
        catalog_only=True,
    )
    state = load_state(workspace)
    increments: list[int] = []
    for exercise_id in list(state.selected_exercises):
        previous = state.score
        _accept_exercise(workspace, state, exercise_id)
        increments.append(state.score - previous)
    assert increments == [5] * 20
    assert state.score == state.score_target == 100
    assert state.finished
