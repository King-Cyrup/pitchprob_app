"""Select the most confident result forecasts and correct-score forecasts."""

import math

from markets_menu import EVENTS

TOP_LEAGUES = ("PL", "PD", "SA", "BL1")


def best_pick(probabilities: dict[str, float]) -> tuple[str, float]:
    event = max(EVENTS, key=lambda name: probabilities[name])
    return event, probabilities[event]


def build_slate(candidates: list[dict], n: int = 13) -> dict:
    if n < 1:
        raise ValueError("n must be positive.")
    picks = []
    for candidate in candidates:
        if candidate["league"] not in TOP_LEAGUES:
            continue
        event, probability = best_pick(candidate["probs"])
        picks.append({
            "id": candidate["id"],
            "league": candidate["league"],
            "home": candidate["home"],
            "away": candidate["away"],
            "home_crest": candidate.get("home_crest"),
            "away_crest": candidate.get("away_crest"),
            "kickoff_utc": candidate["kickoff_utc"],
            "event": event,
            "label": EVENTS[event][0],
            "p": probability,
            "probs": candidate["probs"],
        })
    picks.sort(key=lambda pick: (-pick["p"], pick["kickoff_utc"], pick["id"]))
    chosen = picks[:n]
    return {
        "picks": chosen,
        "n": len(chosen),
        "expected_correct": sum(pick["p"] for pick in chosen),
        "chance_all_correct": math.prod(pick["p"] for pick in chosen) if chosen else 0.0,
    }


def correct_score_picks(candidates: list[dict], n: int = 4) -> dict:
    if n < 1:
        raise ValueError("n must be positive.")
    ranked = sorted(
        (candidate for candidate in candidates if candidate.get("top_scores")),
        key=lambda candidate: (-candidate["top_scores"][0][1], candidate["kickoff_utc"], candidate["id"]),
    )[:n]
    picks = [
        {
            "id": candidate["id"],
            "league": candidate["league"],
            "home": candidate["home"],
            "away": candidate["away"],
            "home_crest": candidate.get("home_crest"),
            "away_crest": candidate.get("away_crest"),
            "kickoff_utc": candidate["kickoff_utc"],
            "score": candidate["top_scores"][0][0],
            "p": candidate["top_scores"][0][1],
            "alternatives": candidate["top_scores"][1:3],
        }
        for candidate in ranked
    ]
    return {
        "picks": picks,
        "expected_correct": sum(pick["p"] for pick in picks),
        "chance_all_correct": math.prod(pick["p"] for pick in picks) if picks else 0.0,
    }
