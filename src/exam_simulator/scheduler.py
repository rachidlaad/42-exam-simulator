"""Exercise selection across standard and final-exam difficulty levels."""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence

from .models import Exercise


CANONICAL_ALIASES = {
    "hello_exam": "hello",
    "countdown_exam": "ft_countdown",
    "echo_arg": "aff_first_param",
}


def canonical_exercise_key(exercise: Exercise) -> str:
    """Return the identity used to prevent exact and equivalent duplicates."""
    return CANONICAL_ALIASES.get(exercise.id, exercise.assignment_name.strip().lower())


def select_exercises(
    catalog: Sequence[Exercise],
    *,
    rng: random.Random | None = None,
    difficulty_plan: Sequence[int] = (1, 2, 3, 4),
    malloc_exercises_at_end: int = 0,
    exam_format: str = "standard",
    unique_families: bool = False,
    max_per_category: int | None = None,
) -> list[Exercise]:
    if not difficulty_plan:
        raise ValueError("The difficulty plan cannot be empty")
    if any(
        later < earlier
        for earlier, later in zip(difficulty_plan, difficulty_plan[1:])
    ):
        raise ValueError("Difficulty must increase gradually and never decrease")
    chooser = rng or random.SystemRandom()
    count = min(max(0, malloc_exercises_at_end), len(difficulty_plan))
    tail_start = len(difficulty_plan) - count
    reserved: dict[int, Exercise] = {}
    reserved_ids: set[str] = set()
    reserved_keys: set[str] = set()
    for position in range(tail_start, len(difficulty_plan)):
        level = difficulty_plan[position]
        malloc_candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.exam_format == exam_format
                and exercise.requires_malloc
                and exercise.gradable
                and exercise.id not in reserved_ids
                and canonical_exercise_key(exercise) not in reserved_keys
            )
        ]
        if malloc_candidates:
            choice = chooser.choice(malloc_candidates)
            reserved[position] = choice
            reserved_ids.add(choice.id)
            reserved_keys.add(canonical_exercise_key(choice))

    selected: list[Exercise] = []
    selected_ids = set(reserved_ids)
    selected_keys = set(reserved_keys)
    selected_families = {
        exercise.family or canonical_exercise_key(exercise)
        for exercise in reserved.values()
    }
    category_counts = Counter(exercise.category for exercise in reserved.values())
    for position, level in enumerate(difficulty_plan):
        if position in reserved:
            selected.append(reserved[position])
            continue
        candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.exam_format == exam_format
                and exercise.gradable
                and exercise.id not in selected_ids
                and canonical_exercise_key(exercise) not in selected_keys
                and (
                    not unique_families
                    or (exercise.family or canonical_exercise_key(exercise))
                    not in selected_families
                )
                and (
                    max_per_category is None
                    or category_counts[exercise.category] < max_per_category
                )
            )
        ]
        if not candidates:
            raise ValueError(
                f"Not enough unique gradable exercises are available for level {level}"
            )
        choice = chooser.choice(candidates)
        selected.append(choice)
        selected_ids.add(choice.id)
        selected_keys.add(canonical_exercise_key(choice))
        selected_families.add(choice.family or canonical_exercise_key(choice))
        category_counts[choice.category] += 1
    if len({canonical_exercise_key(exercise) for exercise in selected}) != len(
        selected
    ):
        raise ValueError("Duplicate exercises were selected")
    if any(
        later.level < earlier.level
        for earlier, later in zip(selected, selected[1:])
    ):
        raise ValueError("Selected exercise difficulty is not monotonic")
    return selected
