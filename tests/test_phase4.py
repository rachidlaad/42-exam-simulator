from __future__ import annotations

import json
from pathlib import Path

import pytest
import requests

from exam_simulator.allowed_functions import validate_submission
from exam_simulator.catalog import get_exercise
from exam_simulator.importer import import_subjects, parse_html
from exam_simulator.workspace import create_workspace

from .test_phase2 import submit


HTML = """<html><body><pre>
====================./0-0-tiny.txt====================
Assignment name  : tiny
Expected files   : tiny.c
Allowed functions: write
--------------------------------------------------------------------------------

Write a tiny program.

Example:
$> ./tiny
ok
============================================================

====================./1-0-broken.txt====================
Assignment name  : broken
Expected files   : *.c
Allowed functions: write
--------------------------------------------------------------------------------
This section cannot be imported reliably.
============================================================
</pre></body></html>"""


class Response:
    text = HTML

    @staticmethod
    def raise_for_status() -> None:
        return None


class Http:
    @staticmethod
    def get(url: str, timeout: int) -> Response:
        return Response()


class Offline:
    @staticmethod
    def get(url: str, timeout: int) -> Response:
        raise requests.ConnectionError("offline")


def test_importer_parses_metadata_and_preserves_wildcard_sections(
    tmp_path: Path,
) -> None:
    report = import_subjects(
        url="https://example.test/exercises",
        destination=tmp_path / "catalog",
        http=Http,
    )
    assert report.imported == ["tiny", "broken"]
    assert not report.issues
    document = json.loads(
        (tmp_path / "catalog" / "catalog.yml").read_text(encoding="utf-8")
    )
    exercises = {item["id"]: item for item in document["exercises"]}
    tiny = exercises["tiny"]
    assert tiny["expected_files"] == ["tiny.c"]
    assert tiny["source_url"] == "https://example.test/exercises"
    assert tiny["gradable"] is False
    assert tiny["test_module"] == ""
    assert (tmp_path / "catalog" / "cache" / "exam-review.html").is_file()
    subject = (tmp_path / "catalog" / "subjects" / "tiny.txt").read_text()
    assert "Write a tiny program." in subject
    assert exercises["broken"]["expected_files"] == ["*.c"]
    assert exercises["broken"]["gradable"] is False


def test_importer_preserves_reviewed_metadata_without_force(tmp_path: Path) -> None:
    destination = tmp_path / "catalog"
    destination.mkdir()
    existing = {
        "exercises": [
            {
                "id": "tiny",
                "level": 4,
                "assignment_name": "tiny",
                "expected_files": ["reviewed.c"],
                "allowed_functions": [],
                "type": "program",
                "subject_file": "tiny.txt",
                "reviewed": True,
            }
        ]
    }
    (destination / "catalog.yml").write_text(json.dumps(existing), encoding="utf-8")
    report = import_subjects(destination=destination, http=Http)
    assert report.preserved_reviewed == ["tiny"]
    saved = json.loads((destination / "catalog.yml").read_text())
    saved_by_id = {item["id"]: item for item in saved["exercises"]}
    assert saved_by_id["tiny"]["expected_files"] == ["reviewed.c"]


def test_importer_uses_local_fallback_when_offline(tmp_path: Path) -> None:
    destination = tmp_path / "catalog"
    report = import_subjects(destination=destination, http=Offline)
    assert report.used_fallback
    assert (destination / "catalog.yml").is_file()
    assert list((destination / "subjects").glob("*.txt"))


def test_solution_sections_are_not_imported() -> None:
    html = HTML.replace(
        "Example:", "Solution:\\nprintf(\"secret answer\");\\n\\nExample:"
    )
    exercises, _ = parse_html(html, "https://example.test")
    assert "secret answer" not in exercises[0]["_subject"]


def test_forbidden_function_detected_from_object_symbols(tmp_path: Path) -> None:
    assignment = tmp_path / "hello_exam"
    assignment.mkdir()
    (assignment / "hello_exam.c").write_text(
        '#include <stdio.h>\nint main(void) { printf("Hello Exam!\\\\n"); }\n',
        encoding="utf-8",
    )
    result = validate_submission(assignment, get_exercise("hello_exam"))
    assert not result.valid
    assert result.reason == "forbidden function"
    assert result.symbol == "printf"


def test_forbidden_extra_source_file(tmp_path: Path) -> None:
    assignment = tmp_path / "hello_exam"
    assignment.mkdir()
    (assignment / "hello_exam.c").write_text("int main(void) { return 0; }")
    (assignment / "helper.c").write_text("int helper(void) { return 0; }")
    result = validate_submission(assignment, get_exercise("hello_exam"))
    assert not result.valid
    assert result.reason == "forbidden function"


def test_grademe_reports_forbidden_function(tmp_path: Path) -> None:
    from exam_simulator.grader import grade_pushed

    workspace = tmp_path / "exam"
    create_workspace(workspace)
    source = '#include <stdio.h>\nint main(void) { printf("Hello Exam!\\\\n"); }\n'
    submit(workspace / "rendu", source)
    assert grade_pushed(workspace).reason == "forbidden function"
