"""Small, audited ensemble helpers for 1X2 probability forecasts."""

import numpy as np


def normalized_weighted_average(
    goal_probs: np.ndarray,
    elo_probs: np.ndarray,
    elo_weight: float,
) -> np.ndarray:
    goal_probs = np.asarray(goal_probs, dtype=float)
    elo_probs = np.asarray(elo_probs, dtype=float)
    if goal_probs.shape != elo_probs.shape or goal_probs.ndim != 2 or goal_probs.shape[1] != 3:
        raise ValueError("Goal and Elo probability tables must have shape (n, 3).")
    weight = min(max(float(elo_weight), 0.0), 1.0)
    combined = (1.0 - weight) * goal_probs + weight * elo_probs
    totals = combined.sum(axis=1, keepdims=True)
    if not np.all(totals > 0):
        raise ValueError("Ensemble probability totals must be positive.")
    return combined / totals


def model_agreement(goal_probs: np.ndarray, challenger_probs: np.ndarray) -> float:
    """Per-row agreement: 1 - mean absolute probability difference / 2."""
    goal_probs = np.asarray(goal_probs, dtype=float)
    challenger_probs = np.asarray(challenger_probs, dtype=float)
    if goal_probs.shape != challenger_probs.shape:
        return 0.0
    return float(1.0 - np.mean(np.abs(goal_probs - challenger_probs)) / 2.0)
