"""Exercise selection across four levels."""

from __future__ import annotations

import random
from collections.abc import Sequence

from .models import Exercise


def select_exercises(
    catalog: Sequence[Exercise],
    *,
    rng: random.Random | None = None,
    malloc_exercises_at_end: int = 0,
) -> list[Exercise]:
    chooser = rng or random.SystemRandom()
    selected: list[Exercise] = []
    for level in range(1, 5):
        candidates = [
            exercise
            for exercise in catalog
            if exercise.level == level and exercise.gradable
        ]
        if not candidates:
            raise ValueError(f"No exercises are available for level {level}")
        selected.append(chooser.choice(candidates))
    count = min(max(0, malloc_exercises_at_end), len(selected))
    for position in range(len(selected) - count, len(selected)):
        level = position + 1
        malloc_candidates = [
            exercise
            for exercise in catalog
            if (
                exercise.level == level
                and exercise.requires_malloc
                and exercise.gradable
            )
        ]
        if malloc_candidates:
            selected[position] = chooser.choice(malloc_candidates)
    return selected
