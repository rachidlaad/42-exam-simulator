"""Offline-first exercise statement importer."""

from __future__ import annotations

import json
import re
import shutil
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

from .catalog import CATALOG_PATH, SUBJECTS_PATH
from .config import writable_exercises_dir
from .models import Exercise

DEFAULT_URL = "http://nigal.freeshell.org/42/exam-review.php"
SECTION_RE = re.compile(
    r"={10,}\s*\./(?P<level>\d+)-\d+-(?P<name>[^/\n]+?)\.txt\s*={10,}"
    r"(?P<body>.*?)"
    r"={20,}",
    re.DOTALL,
)
SOLUTION_HEADING_RE = re.compile(
    r"(?im)^\s*(?:answers?|corrections?|solutions?)\s*:"
)


@dataclass
class ImportIssue:
    section: str
    reason: str


@dataclass
class ImportReport:
    source_url: str
    imported_at: str
    downloaded: bool
    used_cache: bool = False
    used_fallback: bool = False
    imported: list[str] = field(default_factory=list)
    preserved_reviewed: list[str] = field(default_factory=list)
    issues: list[ImportIssue] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["parsed_count"] = len(self.imported)
        return value


def _clean_body(body: str) -> str:
    match = SOLUTION_HEADING_RE.search(body)
    if match:
        body = body[: match.start()]
    return body.strip()


def parse_html(html: str, source_url: str) -> tuple[list[dict[str, Any]], list[ImportIssue]]:
    soup = BeautifulSoup(html, "html.parser")
    text = "\n".join(pre.get_text("\n") for pre in soup.find_all("pre"))
    exercises: list[dict[str, Any]] = []
    issues: list[ImportIssue] = []
    seen: set[str] = set()
    for match in SECTION_RE.finditer(text):
        raw_name = match.group("name").strip()
        body = _clean_body(match.group("body"))
        assignment = re.search(r"(?im)^Assignment name\s*:\s*(.+?)\s*$", body)
        expected = re.search(r"(?im)^Expected files?\s*:\s*(.+?)\s*$", body)
        allowed = re.search(r"(?im)^Allowed functions?\s*:\s*(.+?)\s*$", body)
        if not (assignment and expected and allowed):
            issues.append(ImportIssue(raw_name, "missing required metadata"))
            continue
        assignment_name = assignment.group(1).strip()
        exercise_id = re.sub(r"[^a-zA-Z0-9_]+", "_", assignment_name).strip("_")
        if not exercise_id or exercise_id in seen:
            issues.append(ImportIssue(raw_name, "duplicate or invalid assignment name"))
            continue
        expected_files = [
            item.strip() for item in expected.group(1).split(",") if item.strip()
        ]
        if not expected_files or any("*" in item for item in expected_files):
            issues.append(ImportIssue(raw_name, "wildcard or missing expected files"))
            continue
        allowed_text = allowed.group(1).strip()
        allowed_functions = (
            []
            if allowed_text.lower() in {"none", ""}
            else [item.strip() for item in allowed_text.split(",") if item.strip()]
        )
        raw_level = int(match.group("level"))
        level = min(4, raw_level + 1)
        exercise_type = (
            "function"
            if re.search(r"function must be declared|following function", body, re.I)
            else "program"
        )
        record = {
            "id": exercise_id,
            "level": level,
            "assignment_name": assignment_name,
            "expected_files": expected_files,
            "allowed_functions": allowed_functions,
            "type": exercise_type,
            "subject_file": f"{exercise_id}.txt",
            "timeout_seconds": 2,
            "memory_limit_mb": 64,
            "requires_malloc": "malloc" in allowed_functions,
            "test_module": "",
            "gradable": False,
            "source_url": source_url,
            "imported_at": datetime.now(UTC).isoformat(),
            "reviewed": False,
            "_subject": body.rstrip() + "\n",
        }
        exercises.append(record)
        seen.add(exercise_id)
    if not exercises:
        issues.append(ImportIssue("document", "no reliable exercise sections found"))
    return exercises, issues


def _read_document(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"exercises": []}
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    return value if isinstance(value, dict) else {"exercises": []}


def _write_json_atomic(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    temporary.replace(path)


def _copy_fallback(destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    catalog_target = destination / "catalog.yml"
    if not catalog_target.exists():
        shutil.copy2(CATALOG_PATH, catalog_target)
    target_subjects = destination / "subjects"
    target_subjects.mkdir(parents=True, exist_ok=True)
    for source in SUBJECTS_PATH.glob("*.txt"):
        target = target_subjects / source.name
        if not target.exists():
            shutil.copy2(source, target)


def import_subjects(
    *,
    url: str = DEFAULT_URL,
    destination: Path | None = None,
    force: bool = False,
    http: Any = requests,
) -> ImportReport:
    destination = destination or writable_exercises_dir()
    cache = destination / "cache" / "exam-review.html"
    imported_at = datetime.now(UTC).isoformat()
    report = ImportReport(url, imported_at, downloaded=False)
    html: str | None = None
    try:
        response = http.get(url, timeout=20)
        response.raise_for_status()
        html = response.text
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(html, encoding="utf-8")
        report.downloaded = True
    except (requests.RequestException, OSError) as exc:
        if cache.exists():
            html = cache.read_text(encoding="utf-8")
            report.used_cache = True
            report.issues.append(ImportIssue("download", str(exc)))
        else:
            _copy_fallback(destination)
            report.used_fallback = True
            report.issues.append(ImportIssue("download", str(exc)))
            _write_json_atomic(destination / "import-report.json", report.to_dict())
            return report

    parsed, issues = parse_html(html, url)
    report.issues.extend(issues)
    catalog_path = destination / "catalog.yml"
    existing_document = _read_document(catalog_path)
    existing = {
        item["id"]: item
        for item in existing_document.get("exercises", [])
        if isinstance(item, dict) and "id" in item
    }
    subjects = destination / "subjects"
    subjects.mkdir(parents=True, exist_ok=True)
    for record in parsed:
        exercise_id = record["id"]
        old = existing.get(exercise_id)
        if old and old.get("reviewed") and not force:
            report.preserved_reviewed.append(exercise_id)
            continue
        subject = record.pop("_subject")
        (subjects / record["subject_file"]).write_text(subject, encoding="utf-8")
        existing[exercise_id] = record
        report.imported.append(exercise_id)
    document = {
        "source_url": url,
        "imported_at": imported_at,
        "exercises": sorted(existing.values(), key=lambda item: (item["level"], item["id"])),
    }
    _write_json_atomic(catalog_path, document)
    _write_json_atomic(destination / "import-report.json", report.to_dict())
    return report
