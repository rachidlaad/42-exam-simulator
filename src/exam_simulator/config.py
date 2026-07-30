"""Configuration loading.

The shipped ``.yml`` files use JSON syntax, which is a strict subset of YAML.
This keeps runtime parsing in the standard library.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def load_config(name: str) -> dict[str, Any]:
    path = project_root() / "config" / name
    with path.open(encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Configuration must be an object: {path}")
    return value


def exam_config() -> dict[str, Any]:
    return load_config("exam.yml")


def cooldown_config() -> dict[str, Any]:
    return load_config("cooldowns.yml")

