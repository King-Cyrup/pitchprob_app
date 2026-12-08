"""Learned eligibility rules for 1X2 predictions.

The default thresholds are deliberately conservative and are replaced by
out-of-sample evidence when enough graded snapshots are available.
"""

import math
from typing import Iterable


def high_confidence_threshold(
    observations: Iterable[tuple[float, float, bool]],
) -> tuple[float, float]:
    """Choose thresholds from (top_probability, probability_gap, correct).

    The function requires at least 200 observations. Otherwise it returns a
    conservative fallback that is not claimed to be validated.
    """
    rows = list(observations)
    if len(rows) < 200:
        return 0.60, 0.12

    candidates = [(prob, gap) for prob, gap, _ in rows]
    probability_levels = sorted({round(prob, 2) for prob, _ in candidates})
    gap_levels = sorted({round(gap, 2) for _, gap in candidates})

    best = (0.60, 0.12)
    best_score = -math.inf
    for probability in probability_levels:
        if probability < 0.50:
            continue
        for gap in gap_levels:
            eligible = [
                correct for top, spread, correct in rows
                if top >= probability and spread >= gap
            ]
            if len(eligible) < 200:
                continue
            hit_rate = sum(eligible) / len(eligible)
            coverage = len(eligible) / len(rows)
            score = hit_rate - 0.10 * (1 - coverage)
            if score > best_score:
                best_score = score
                best = (probability, gap)
    return best


def classify(probabilities: dict[str, float], data_complete: bool = True,
             model_agreement: float = 1.0,
             thresholds: tuple[float, float] | None = None) -> dict:
    """Return a conservative confidence classification."""
    top_name = max(probabilities, key=probabilities.get)
    top_probability = float(probabilities[top_name])
    ordered = sorted((float(value) for value in probabilities.values()), reverse=True)
    gap = ordered[0] - ordered[1]
    minimum_probability, minimum_gap = thresholds or (0.60, 0.12)

    if (
        data_complete
        and model_agreement >= 0.75
        and top_probability >= minimum_probability
        and gap >= minimum_gap
    ):
        classification = "HIGH CONFIDENCE"
    elif data_complete and model_agreement >= 0.50 and top_probability >= 0.50:
        classification = "MODERATE CONFIDENCE"
    else:
        classification = "NO PICK"

    return {
        "classification": classification,
        "pick": None if classification == "NO PICK" else top_name,
        "top_probability": top_probability,
        "probability_gap": gap,
        "data_complete": data_complete,
        "model_agreement": model_agreement,
    }
