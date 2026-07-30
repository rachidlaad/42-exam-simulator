from pathlib import Path

from exam_simulator.auth import authenticate
from exam_simulator.session import load_state
from exam_simulator.workspace import create_workspace


def test_wrong_login() -> None:
    assert not authenticate("exam", "wrong")
    assert not authenticate("wrong", "exam")


def test_correct_login() -> None:
    assert authenticate("exam", "exam")


def test_workspace_creation(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    assert (workspace / "rendu").is_dir()
    assert (workspace / "subjects" / "hello_exam.txt").is_file()
    assert (workspace / "traces").is_dir()
    assert (workspace / ".exam" / "state.json").is_file()


def test_session_state_resumes(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    first = load_state(workspace)
    second = load_state(workspace)
    assert first.session_id == second.session_id
    assert second.current_exercise == "hello_exam"

