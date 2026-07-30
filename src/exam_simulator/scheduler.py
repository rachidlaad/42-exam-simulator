"""Exercise selection across four levels."""

from __future__ import annotations

import random
from collections.abc import Sequence

from .models import Exercise


def select_exercises(
    catalog: Sequence[Exercise], *, rng: random.Random | None = None
) -> list[Exercise]:
    chooser = rng or random.SystemRandom()
    selected: list[Exercise] = []
    for level in range(1, 5):
        candidates = [exercise for exercise in catalog if exercise.level == level]
        if not candidates:
            raise ValueError(f"No exercises are available for level {level}")
        selected.append(chooser.choice(candidates))
    return selected

