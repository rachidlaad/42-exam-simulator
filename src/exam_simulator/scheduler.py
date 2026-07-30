"""Exercise selection across four levels."""

from __future__ import annotations

import random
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
) -> list[Exercise]:
    if not difficulty_plan:
        raise ValueError("The difficulty plan cannot be empty")
    if any(
        later < earlier
        for earlier, later in zip(difficulty_plan, difficulty_plan[1:])
    ):
        raise ValueError("Difficulty must increase gradually and never decrease")
    chooser = rng or random.SystemRandom()
    selected: list[Exercise] = []
    selected_ids: set[str] = set()
    selected_keys: set[str] = set()
    for level in difficulty_plan:
        candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.gradable
                and exercise.id not in selected_ids
                and canonical_exercise_key(exercise) not in selected_keys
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
    count = min(max(0, malloc_exercises_at_end), len(selected))
    for position in range(len(selected) - count, len(selected)):
        level = difficulty_plan[position]
        malloc_candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.requires_malloc
                and exercise.gradable
                and (
                    exercise.id not in selected_ids
                    or exercise.id == selected[position].id
                )
                and (
                    canonical_exercise_key(exercise) not in selected_keys
                    or exercise.id == selected[position].id
                )
            )
        ]
        if malloc_candidates:
            selected_ids.discard(selected[position].id)
            selected_keys.discard(canonical_exercise_key(selected[position]))
            choice = chooser.choice(malloc_candidates)
            selected[position] = choice
            selected_ids.add(choice.id)
            selected_keys.add(canonical_exercise_key(choice))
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
