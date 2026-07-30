from __future__ import annotations

import random

import pytest

import exam_simulator.workspace as workspace_module
from exam_simulator.catalog import get_exercise
from exam_simulator.scheduler import select_exercises


TEST_SEQUENCE = [
    "hello_exam",
    "aff_a",
    "ft_countdown",
    "echo_arg",
    "first_word",
    "ft_strlen",
    "sign_label",
    "inter",
    "ft_range",
    "ft_itoa",
]


@pytest.fixture(autouse=True, scope="session")
def explicitly_enable_test_host_fallback():
    """The CI test fixtures are trusted; production remains Docker-first."""
    patcher = pytest.MonkeyPatch()
    patcher.setenv("EXAM_SIMULATOR_ALLOW_HOST_FALLBACK", "1")
    yield
    patcher.undo()


@pytest.fixture(autouse=True)
def deterministic_workspace_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    def select_for_tests(catalog, **kwargs):
        difficulty_plan = list(kwargs.get("difficulty_plan", ()))
        if difficulty_plan == [1, 1, 1, 2, 2, 2, 3, 3, 4, 4]:
            return [get_exercise(exercise_id) for exercise_id in TEST_SEQUENCE]
        return select_exercises(catalog, rng=random.Random(0), **kwargs)

    monkeypatch.setattr(
        workspace_module, "select_exercises", select_for_tests
    )
