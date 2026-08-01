"""Configuration loading.

The shipped ``.yml`` files use JSON syntax, which is a strict subset of YAML.
This keeps runtime parsing in the standard library.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def user_data_root() -> Path:
    xdg = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg).expanduser() if xdg else Path.home() / ".local" / "share"
    return base / "exam-simulator"


def candidate_data_roots() -> list[Path]:
    roots: list[Path] = []
    configured = os.environ.get("EXAM_SIMULATOR_DATA_DIR")
    if configured:
        roots.append(Path(configured).expanduser().resolve())
    roots.extend(
        [
            user_data_root(),
            project_root(),
            Path(sys.prefix) / "share" / "exam-simulator",
        ]
    )
    unique: list[Path] = []
    for root in roots:
        if root not in unique:
            unique.append(root)
    return unique


def find_data_file(relative: Path) -> Path:
    for root in candidate_data_roots():
        candidate = root / relative
        if candidate.exists():
            return candidate
    searched = ", ".join(str(root / relative) for root in candidate_data_roots())
    raise FileNotFoundError(f"Cannot find simulator data file; searched: {searched}")


def writable_exercises_dir() -> Path:
    configured = os.environ.get("EXAM_SIMULATOR_DATA_DIR")
    if configured:
        return Path(configured).expanduser().resolve() / "exercises"
    development = project_root() / "exercises"
    if development.exists():
        return development
    return user_data_root() / "exercises"


def runtime_temp_root() -> Path:
    """Prefer the native Linux temp filesystem, especially under WSL."""
    configured = os.environ.get("EXAM_SIMULATOR_TMP_DIR")
    root = Path(configured).expanduser().resolve() if configured else Path("/tmp")
    root.mkdir(parents=True, exist_ok=True)
    return root


def load_config(name: str) -> dict[str, Any]:
    path = find_data_file(Path("config") / name)
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Configuration must be an object: {path}")
    return value


def exam_config() -> dict[str, Any]:
    return load_config("exam.yml")


def exam_format_config(exam_format: str) -> dict[str, Any]:
    """Return the scoring and scheduling configuration for a session format."""
    config = exam_config()
    if exam_format == "standard":
        return config
    if exam_format == "final":
        value = config.get("final_exam")
        if not isinstance(value, dict):
            raise ValueError("Final exam configuration is missing")
        return value
    raise ValueError(f"Unknown exam format: {exam_format}")


def points_for_level(exam_format: str, level: int) -> int:
    config = exam_format_config(exam_format)
    by_level = config.get("points_by_level")
    if isinstance(by_level, dict):
        return int(by_level[str(level)])
    return int(config.get("points_per_exercise", 10))


def cooldown_config() -> dict[str, Any]:
    return load_config("cooldowns.yml")
