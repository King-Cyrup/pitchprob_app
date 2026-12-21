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


def learn_weight(champion_probs: np.ndarray, challenger_probs: np.ndarray,
                 outcomes: np.ndarray, candidate_weights=None) -> dict:
    """Learn a weighted probability combination on chronological observations only."""
    champion_probs = np.asarray(champion_probs, dtype=float)
    challenger_probs = np.asarray(challenger_probs, dtype=float)
    outcomes = np.asarray(outcomes, dtype=int)
    if champion_probs.shape != challenger_probs.shape or champion_probs.ndim != 2:
        raise ValueError("Champion and challenger probability tables must have the same shape.")
    if champion_probs.shape[0] != len(outcomes) or champion_probs.shape[1] != 3:
        raise ValueError("Probability tables must contain (n, 3) observations.")
    if len(outcomes) < 500:
        return {
            "eligible": False,
            "n": len(outcomes),
            "weight": 0.0,
            "reason": "At least 500 chronological observations are required.",
        }
    weights = np.asarray(
        candidate_weights
        if candidate_weights is not None
        else np.linspace(0.0, 1.0, 21),
        dtype=float,
    )
    best_weight = 0.0
    best_loss = float("inf")
    for weight in weights:
        combined = normalized_weighted_average(
            champion_probs,
            challenger_probs,
            float(weight),
        )
        selected = combined[np.arange(len(outcomes)), outcomes]
        loss = float(-np.log(np.clip(selected, 1e-12, 1.0)).mean())
        if loss < best_loss:
            best_loss = loss
            best_weight = float(weight)
    return {
        "eligible": True,
        "n": len(outcomes),
        "weight": best_weight,
        "logloss": best_loss,
    }


def apply_validated_weight(champion_probs: np.ndarray,
                           challenger_probs: np.ndarray,
                           learned_weight: dict,
                           validation: dict) -> np.ndarray:
    """Keep the champion unless matched out-of-sample evidence accepts the challenger."""
    champion_probs = np.asarray(champion_probs, dtype=float)
    challenger_probs = np.asarray(challenger_probs, dtype=float)
    if champion_probs.shape != challenger_probs.shape:
        raise ValueError("Champion and challenger probability tables must have the same shape.")
    n = int(validation.get("n", 0))
    gain = float(validation.get("gain", 0.0))
    low = float(validation.get("low", 0.0))
    eligible = (
        learned_weight.get("eligible") is True
        and n >= 500
        and low > 0
        and gain >= 0.002
    )
    if not eligible:
        return champion_probs.copy()
    return normalized_weighted_average(
        champion_probs,
        challenger_probs,
        float(learned_weight["weight"]),
    )
