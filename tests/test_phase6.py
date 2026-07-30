from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from exam_simulator.catalog import get_exercise
from exam_simulator.cli import default_workspace, finish_command, reset_command
from exam_simulator.git_server import latest_pushed_commit
from exam_simulator.grader import GradeResult, grade_pushed
from exam_simulator.sandbox import DockerSandbox, ProcessResult, SandboxUnavailable
from exam_simulator.session import (
    ExamExpired,
    SubmissionUnavailable,
    load_state,
    save_state,
)
from exam_simulator.traces import grading_results
from exam_simulator.workspace import create_workspace

from .test_phase2 import CORRECT, submit


def test_status_source_reads_remote_head(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    assert latest_pushed_commit(workspace) is None
    submit(workspace / "rendu", CORRECT)
    commit = latest_pushed_commit(workspace)
    assert commit is not None and len(commit) == 40


def test_finish_preserves_student_work(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    marker = workspace / "rendu" / "notes.txt"
    marker.write_text("keep me", encoding="utf-8")
    assert finish_command(["--workspace", str(workspace), "--yes"]) == 0
    assert load_state(workspace).finished
    assert marker.read_text(encoding="utf-8") == "keep me"


def test_reset_archives_previous_session(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    old_id = load_state(workspace).session_id
    marker = workspace / "rendu" / "notes.txt"
    marker.write_text("archived", encoding="utf-8")
    assert reset_command(["--workspace", str(workspace), "--yes"]) == 0
    assert load_state(workspace).session_id != old_id
    archives = list(tmp_path.glob("exam-archive-*"))
    assert len(archives) == 1
    assert (archives[0] / "rendu" / "notes.txt").read_text() == "archived"
    assert (workspace / ".server" / "rendu.git" / "HEAD").is_file()


def test_reset_can_start_a_hard_session(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    assert (
        reset_command(
            [
                "--workspace",
                str(workspace),
                "-hard",
                "3",
                "--yes",
            ]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.minimum_level == 3
    assert all(get_exercise(item).level >= 3 for item in state.selected_exercises)


def test_reset_can_disable_the_timer(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    assert (
        reset_command(
            [
                "--workspace",
                str(workspace),
                "-timeoff",
                "--yes",
            ]
        )
        == 0
    )
    state = load_state(workspace)
    assert state.mode == "exam"
    assert state.duration_seconds == 0
    assert not state.finished


def test_timeoff_session_never_expires(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace, time_limit_enabled=False)
    state = load_state(workspace)
    state.started_at = (datetime.now(UTC) - timedelta(days=7)).isoformat()
    save_state(workspace, state)
    with pytest.raises(SubmissionUnavailable):
        grade_pushed(workspace)
    assert not load_state(workspace).finished


def test_exam_time_expiration_finishes_session(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    state = load_state(workspace)
    state.started_at = (datetime.now(UTC) - timedelta(hours=4)).isoformat()
    state.duration_seconds = 1
    save_state(workspace, state)
    with pytest.raises(ExamExpired, match="not graded"):
        grade_pushed(workspace)
    assert load_state(workspace).finished
    assert load_state(workspace).attempt_counts == {}
    assert grading_results(workspace) == []


def test_missing_push_is_not_counted_as_a_code_failure(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    with pytest.raises(SubmissionUnavailable, match="Commit your work"):
        grade_pushed(workspace)
    state = load_state(workspace)
    assert state.attempt_counts == {}
    assert state.consecutive_failures == 0


def test_docker_security_flags() -> None:
    sandbox = DockerSandbox("test-image")
    command = sandbox._base(
        name="fixed-test-name",
        memory_limit_mb=64,
        mounts=[(Path("/tmp"), "/input", "readonly")],
    )
    joined = " ".join(command)
    assert "--network none" in joined
    assert "--read-only" in command
    assert "--user 10001:10001" in joined
    assert "--cap-drop ALL" in joined
    assert "--pids-limit 32" in joined
    assert "--memory 64m" in joined
    assert "readonly" in joined


def test_docker_timeout_is_enforced_inside_started_container(
    tmp_path: Path, monkeypatch
) -> None:
    executable = tmp_path / "submission"
    executable.write_text("", encoding="utf-8")
    captured: dict[str, object] = {}

    def fake_run(command, *, name, timeout_seconds):
        captured["command"] = command
        captured["outer_timeout"] = timeout_seconds
        return ProcessResult(124, b"", b"")

    monkeypatch.setattr(DockerSandbox, "_run_container", staticmethod(fake_run))
    result = DockerSandbox("test-image").execute(
        executable,
        [],
        timeout_seconds=2,
        memory_limit_mb=64,
    )
    assert result.timed_out
    assert "/usr/bin/timeout" in captured["command"]
    assert captured["outer_timeout"] == 12


def test_docker_startup_stall_is_not_a_student_timeout(
    tmp_path: Path, monkeypatch
) -> None:
    executable = tmp_path / "submission"
    executable.write_text("", encoding="utf-8")

    def fake_run(command, *, name, timeout_seconds):
        return ProcessResult(-1, b"", b"", timed_out=True)

    monkeypatch.setattr(DockerSandbox, "_run_container", staticmethod(fake_run))
    with pytest.raises(SandboxUnavailable, match="not graded"):
        DockerSandbox("test-image").execute(
            executable,
            [],
            timeout_seconds=2,
            memory_limit_mb=64,
        )


def test_distribution_declares_all_console_commands() -> None:
    pyproject = (
        Path(__file__).resolve().parents[1] / "pyproject.toml"
    ).read_text(encoding="utf-8")
    for command in (
        "examshell",
        "grademe",
        "status",
        "finish",
        "finished",
        "exam-import-subjects",
        "exam-reset",
    ):
        assert f'{command} = "exam_simulator.cli:' in pyproject
    assert "share/exam-simulator/exercises" in pyproject


def test_trace_logs_are_json_lines(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    for path in (workspace / "traces").glob("*.log"):
        for line in path.read_text(encoding="utf-8").splitlines():
            assert isinstance(json.loads(line), dict)


def test_commands_discover_workspace_from_inside_rendu(
    tmp_path: Path, monkeypatch
) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    monkeypatch.chdir(workspace / "rendu")
    assert default_workspace() == workspace
