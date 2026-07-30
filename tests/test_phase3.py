from __future__ import annotations

from pathlib import Path

import pytest

import exam_simulator.grader as grader_module
from exam_simulator.cooldown import CooldownActive, remaining_cooldown
from exam_simulator.grader import GradeResult, grade_pushed
from exam_simulator.session import SessionLocked, load_state, session_lock
from exam_simulator.workspace import create_workspace

from .test_phase2 import CORRECT, WRONG, submit


def test_failed_attempt_cooldown(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", WRONG)
    assert grade_pushed(workspace).reason == "wrong output"
    assert remaining_cooldown(load_state(workspace)) == 0
    assert grade_pushed(workspace).reason == "wrong output"
    state = load_state(workspace)
    assert state.consecutive_failures == 2
    assert 29 <= remaining_cooldown(state) <= 30
    with pytest.raises(CooldownActive):
        grade_pushed(workspace)


def test_success_unlocks_next_subject(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", CORRECT)
    assert grade_pushed(workspace).accepted
    state = load_state(workspace)
    assert state.score == 10
    assert state.current_index == 1
    assert state.current_level == 1
    assert state.current_exercise == "aff_a"
    assert (workspace / "subjects" / "hello_exam.txt").is_file()
    assert (workspace / "subjects" / "aff_a.txt").is_file()


def test_score_reaches_100(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", CORRECT)
    monkeypatch.setattr(
        grader_module,
        "grade_snapshot",
        lambda snapshot, exercise: GradeResult(True, "accepted"),
    )
    for expected_score in range(10, 101, 10):
        assert grade_pushed(workspace).accepted
        assert load_state(workspace).score == expected_score
    state = load_state(workspace)
    assert state.current_exercise == ""
    assert len(state.passed_exercises) == 10
    assert state.current_index == 9


def test_two_grademe_calls_are_locked(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    with session_lock(workspace):
        with pytest.raises(SessionLocked):
            grade_pushed(workspace)


def test_traces_are_written_without_password(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    events = (workspace / "traces" / "events.log").read_text(encoding="utf-8")
    assert "session_start" in events
    assert '"password"' not in events
