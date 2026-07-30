"""Load exercise metadata and public subjects from the local catalog."""

from __future__ import annotations

import json
from pathlib import Path

from .config import find_data_file
from .models import Exercise


CATALOG_PATH = find_data_file(Path("exercises") / "catalog.yml")
SUBJECTS_PATH = CATALOG_PATH.parent / "subjects"


def load_catalog() -> list[Exercise]:
    with CATALOG_PATH.open(encoding="utf-8") as stream:
        document = json.load(stream)
    return [Exercise.from_dict(value) for value in document["exercises"]]


CATALOG = load_catalog()


def get_exercise(exercise_id: str) -> Exercise:
    for exercise in CATALOG:
        if exercise.id == exercise_id:
            return exercise
    raise KeyError(f"Unknown exercise: {exercise_id}")


def get_subject(exercise_id: str) -> str:
    exercise = get_exercise(exercise_id)
    return (SUBJECTS_PATH / exercise.subject_file).read_text(encoding="utf-8")
