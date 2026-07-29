from __future__ import annotations

import random
from collections.abc import Iterable
from statistics import mean


def percentile(values: list[float], percentage: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percentage
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] * (1 - fraction) + ordered[upper] * fraction


def bootstrap_mean_difference(
    pairs: Iterable[tuple[float, float]],
    *,
    samples: int = 2000,
    seed: int = 42,
) -> dict[str, float | int]:
    differences = [candidate - baseline for baseline, candidate in pairs]
    if not differences:
        return {"pairedCases": 0, "meanDifference": 0.0, "ci95Low": 0.0, "ci95High": 0.0}
    randomizer = random.Random(seed)
    bootstrapped: list[float] = []
    for _ in range(samples):
        sample = [randomizer.choice(differences) for _ in differences]
        bootstrapped.append(mean(sample))
    return {
        "pairedCases": len(differences),
        "meanDifference": mean(differences),
        "ci95Low": percentile(bootstrapped, 0.025),
        "ci95High": percentile(bootstrapped, 0.975),
    }

