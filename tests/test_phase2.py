from __future__ import annotations

import subprocess
from pathlib import Path

from exam_simulator.git_server import clone_latest_pushed
from exam_simulator.grader import grade_pushed
from exam_simulator.workspace import create_workspace


CORRECT = """#include <unistd.h>
int main(void) {
    write(1, "Hello Exam!\\n", 12);
    return 0;
}
"""

WRONG = """#include <unistd.h>
int main(void) {
    write(1, "Hello Exam!", 11);
    return 0;
}
"""


def git(rendu: Path, *arguments: str) -> None:
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         *arguments],
        cwd=rendu,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def submit(rendu: Path, source: str, *, folder: str = "hello_exam",
           filename: str = "hello_exam.c", push: bool = True) -> None:
    directory = rendu / folder
    directory.mkdir(parents=True, exist_ok=True)
    (directory / filename).write_text(source, encoding="utf-8")
    git(rendu, "add", ".")
    git(rendu, "commit", "-m", "submit")
    if push:
        git(rendu, "push", "-u", "origin", "main")


def test_local_bare_remote_creation(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    assert (workspace / ".server" / "rendu.git" / "HEAD").is_file()
    origin = subprocess.check_output(
        ["git", "remote", "get-url", "origin"],
        cwd=workspace / "rendu",
        text=True,
    ).strip()
    assert origin == str((workspace / ".server" / "rendu.git").resolve())


def test_clone_contains_latest_pushed_commit(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", CORRECT)
    with clone_latest_pushed(workspace) as snapshot:
        assert (snapshot.path / "hello_exam" / "hello_exam.c").is_file()
        assert len(snapshot.commit) == 40


def test_uncommitted_correct_solution_is_not_graded(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    rendu = workspace / "rendu"
    submit(rendu, WRONG)
    (rendu / "hello_exam" / "hello_exam.c").write_text(CORRECT, encoding="utf-8")
    result = grade_pushed(workspace)
    assert not result.accepted
    assert result.reason == "wrong output"


def test_committed_but_unpushed_solution_is_not_graded(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    rendu = workspace / "rendu"
    submit(rendu, WRONG)
    submit(rendu, CORRECT, push=False)
    result = grade_pushed(workspace)
    assert not result.accepted
    assert result.reason == "wrong output"


def test_wrong_folder_is_rejected(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", CORRECT, folder="wrong")
    assert grade_pushed(workspace).reason == "compilation error"


def test_wrong_filename_is_rejected(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", CORRECT, filename="wrong.c")
    assert grade_pushed(workspace).reason == "compilation error"


def test_compilation_failure(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", "this is not C")
    assert grade_pushed(workspace).reason == "compilation error"


def test_exact_output_comparison_and_acceptance(tmp_path: Path) -> None:
    workspace = tmp_path / "exam"
    create_workspace(workspace)
    submit(workspace / "rendu", WRONG)
    rejected = grade_pushed(workspace)
    assert rejected.reason == "wrong output"
    assert "Hidden stress tests: 1/1 failed" in (rejected.detail or "")
    assert "missing final newline" in (rejected.detail or "")

    submit(workspace / "rendu", CORRECT)
    assert grade_pushed(workspace).accepted
