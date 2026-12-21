"""Deterministic gate between model/AI outputs and published probabilities."""

from __future__ import annotations

from typing import Any


DEFAULT_MAX_ADJUSTMENT = 0.05
DEFAULT_MIN_MODEL_AGREEMENT = 0.40


def _normalize_probabilities(probabilities: dict[str, float]) -> dict[str, float]:
    if set(probabilities) != {"H", "D", "A"}:
        raise ValueError("1X2 probability object must contain H, D, and A.")
    values = {key: float(value) for key, value in probabilities.items()}
    if any(value < 0 or value > 1 for value in values.values()):
        raise ValueError("1X2 probabilities must be between 0 and 1.")
    total = sum(values.values())
    if total <= 0:
        raise ValueError("1X2 probabilities must have a positive total.")
    return {key: value / total for key, value in values.items()}


def evidence_complete(context: dict[str, Any]) -> bool:
    modules = context.get("modules", {})
    injury = modules.get("injury", {})
    lineup = modules.get("lineup", {})
    return injury.get("status") == "available" and lineup.get("status") == "available"


def validate_decision(
    *,
    model_probabilities: dict[str, float],
    ai_analysis: dict[str, Any] | None,
    context: dict[str, Any],
    model_agreement: float = 1.0,
    validated_combination: dict[str, Any] | None = None,
    max_adjustment: float = DEFAULT_MAX_ADJUSTMENT,
) -> dict[str, Any]:
    """Apply no AI authority unless evidence, schema, and a validated combination pass."""
    original = _normalize_probabilities(model_probabilities)
    final = dict(original)
    no_pick = False
    reasons: list[str] = []

    if not evidence_complete(context):
        no_pick = True
        reasons.append("Missing verified injury or lineup evidence.")
    if model_agreement < DEFAULT_MIN_MODEL_AGREEMENT:
        no_pick = True
        reasons.append("Model disagreement exceeds the conservative threshold.")

    proposed = None
    if ai_analysis is not None:
        recommendation = ai_analysis.get("recommendation")
        if recommendation not in ("retain", "review", "propose_adjustment"):
            raise ValueError("AI recommendation is malformed.")
        proposed = ai_analysis.get("suggested_adjustment")

    eligible_combination = bool(
        validated_combination
        and validated_combination.get("eligible") is True
        and ai_analysis is not None
        and ai_analysis.get("recommendation") == "propose_adjustment"
        and proposed is not None
        and not no_pick
    )
    if eligible_combination:
        proposed_normalized = _normalize_probabilities(proposed)
        weight = float(validated_combination.get("weight", 0.0))
        weight = min(max(weight, 0.0), 1.0)
        combined = {
            key: (1.0 - weight) * original[key] + weight * proposed_normalized[key]
            for key in ("H", "D", "A")
        }
        combined = _normalize_probabilities(combined)
        for key in ("H", "D", "A"):
            if abs(combined[key] - original[key]) > max_adjustment:
                combined[key] = original[key] + (
                    max_adjustment
                    if combined[key] > original[key]
                    else -max_adjustment
                )
        final = _normalize_probabilities(combined)
    elif ai_analysis is not None and ai_analysis.get("recommendation") == "propose_adjustment":
        reasons.append("AI adjustment rejected by the validated combination gate.")

    pick = None if no_pick else max(final, key=final.get)
    return {
        "original_probabilities": original,
        "ai_probabilities": proposed,
        "final_probabilities": final,
        "no_pick": no_pick,
        "pick": pick,
        "reasons": reasons,
        "adjustment_applied": eligible_combination,
        "max_adjustment": max_adjustment,
    }
