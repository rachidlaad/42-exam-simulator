"""Load exercise metadata and public subjects from the local catalog."""

from __future__ import annotations

import json
from pathlib import Path

from .config import find_data_file
from .final_catalog import final_exercises, final_subject, is_final_exercise
from .models import Exercise


CATALOG_PATH = find_data_file(Path("exercises") / "catalog.yml")
SUBJECTS_PATH = CATALOG_PATH.parent / "subjects"
REGISTRY_PATH = find_data_file(Path("exercises") / "graders" / "registry.json")


def load_catalog() -> list[Exercise]:
    with CATALOG_PATH.open(encoding="utf-8") as stream:
        document = json.load(stream)
    with REGISTRY_PATH.open(encoding="utf-8") as stream:
        registry = json.load(stream)
    programs = set(registry["programs"])
    functions = set(registry["functions"])
    exercises: list[Exercise] = []
    for raw in document["exercises"]:
        value = dict(raw)
        exercise_id = value["id"]
        value["gradable"] = exercise_id in programs or exercise_id in functions
        if exercise_id in programs:
            value["type"] = "program"
        elif exercise_id in functions:
            value["type"] = "function"
        value["test_module"] = exercise_id if value["gradable"] else ""
        exercises.append(Exercise.from_dict(value))
    exercises.extend(final_exercises())
    return exercises


CATALOG = load_catalog()


def get_exercise(exercise_id: str) -> Exercise:
    for exercise in CATALOG:
        if exercise.id == exercise_id:
            return exercise
    raise KeyError(f"Unknown exercise: {exercise_id}")


def get_subject(exercise_id: str) -> str:
    if is_final_exercise(exercise_id):
        return final_subject(exercise_id)
    exercise = get_exercise(exercise_id)
    return (SUBJECTS_PATH / exercise.subject_file).read_text(encoding="utf-8")
