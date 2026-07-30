from __future__ import annotations

import json
from pathlib import Path

from exam_simulator import __version__
from exam_simulator.catalog import CATALOG, get_exercise
from exam_simulator.config import exam_config
from exam_simulator.function_tests import harnesses
from exam_simulator.grader import PROGRAM_TESTS, grade_snapshot
from exam_simulator.session import load_state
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
    assert len(CATALOG) == 72
    assert len(list((catalog_path.parent / "subjects").glob("*.txt"))) == 72


def test_every_gradable_exercise_has_a_hidden_grader() -> None:
    gradable = [exercise for exercise in CATALOG if exercise.gradable]
    assert len(gradable) == 61
    for exercise in gradable:
        if exercise.type == "program":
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


def test_new_exam_has_ten_exercises_and_four_hours(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    state = load_state(workspace)
    assert state.duration_seconds == 14_400
    assert len(state.selected_exercises) == 10
    assert state.current_index == 0
    assert len(list((workspace / "subjects").glob("*.txt"))) == 1


def test_master_version() -> None:
    assert __version__ == "1.0.0"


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
