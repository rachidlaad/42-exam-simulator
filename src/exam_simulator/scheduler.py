"""Exercise selection across four levels."""

from __future__ import annotations

import random
from collections.abc import Sequence

from .models import Exercise


def select_exercises(
    catalog: Sequence[Exercise],
    *,
    rng: random.Random | None = None,
    difficulty_plan: Sequence[int] = (1, 2, 3, 4),
    malloc_exercises_at_end: int = 0,
) -> list[Exercise]:
    chooser = rng or random.SystemRandom()
    selected: list[Exercise] = []
    selected_ids: set[str] = set()
    for level in difficulty_plan:
        candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.gradable
                and exercise.id not in selected_ids
            )
        ]
        if not candidates:
            raise ValueError(
                f"Not enough unique gradable exercises are available for level {level}"
            )
        choice = chooser.choice(candidates)
        selected.append(choice)
        selected_ids.add(choice.id)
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
            )
        ]
        if malloc_candidates:
            selected_ids.discard(selected[position].id)
            choice = chooser.choice(malloc_candidates)
            selected[position] = choice
            selected_ids.add(choice.id)
    return selected
