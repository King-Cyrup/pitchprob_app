"""Shared scoreline-market definitions for forecasts and weekly slate picks."""

import numpy as np

from scoreline import normalize

EVENTS = {
    "H": ("Home win", lambda home, away: home > away),
    "D": ("Draw", lambda home, away: home == away),
    "A": ("Away win", lambda home, away: home < away),
}


def event_probabilities(grid) -> dict[str, float]:
    """Return each result probability from a grid indexed by home, then away goals."""
    probabilities = normalize(grid)
    home_goals, away_goals = np.indices(probabilities.shape)
    return {
        event: float(probabilities[test(home_goals, away_goals)].sum())
        for event, (_, test) in EVENTS.items()
    }


def top_scores(grid, n: int = 3) -> list[tuple[str, float]]:
    if n < 1:
        raise ValueError("n must be positive.")
    probabilities = normalize(grid)
    order = np.argsort(probabilities, axis=None)[::-1][:n]
    width = probabilities.shape[1]
    return [
        (f"{home}-{away}", float(probabilities[home, away]))
        for home, away in (divmod(int(index), width) for index in order)
    ]
