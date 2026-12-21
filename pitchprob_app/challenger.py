"""Champion/challenger evaluation on graded out-of-sample snapshots (design §12.4).

When an AI decision lands, `ai_pipeline` writes a new snapshot version carrying
both the champion's probabilities (`original_probabilities_json`) and the final
validated AI-assisted probabilities (`final_probabilities_json`). Grading picks
the latest pre-kickoff version, so every graded AI-assisted fixture is a paired
out-of-sample observation of the two systems on the same match.

This module compares the pair: mean log loss for each system, the paired delta,
a t-statistic for the improvement, and the §12.4 promotion verdict. A challenger
is only flagged as a promotion candidate with credible out-of-sample evidence —
enough observations, a real gain, and statistical significance. Nothing here
promotes automatically; adoption stays a human decision with the numbers shown.

Results are appended to `challenger_evaluations` so the comparison itself has
history (§12.2 evaluation tracking).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import numpy as np

import db

MIN_OBSERVATIONS = 500     # same gate as the validated combination method
MIN_GAIN = 0.002           # same gate as ensemble.apply_validated_weight
MIN_T_STAT = 2.0           # ~p < 0.05, one-sided, improvement direction

VERDICT_INSUFFICIENT = "insufficient_data"
VERDICT_NO_GAIN = "no_gain"
VERDICT_CANDIDATE = "candidate_promotion"


def _outcome_index(home_goals: int, away_goals: int) -> int:
    if home_goals > away_goals:
        return 0
    return 1 if home_goals == away_goals else 2


def _paired_observations(conn) -> list[dict[str, Any]]:
    rows = conn.execute(
        """WITH eligible AS (
               SELECT s.fd_match_id, s.competition, s.created_at,
                      s.original_probabilities_json, s.final_probabilities_json,
                      ROW_NUMBER() OVER (
                          PARTITION BY s.fd_match_id ORDER BY s.created_at DESC
                      ) AS rn
               FROM forecast_snapshots s
               JOIN grades g ON g.fd_match_id = s.fd_match_id
               WHERE s.ai_analysis_id IS NOT NULL
                 AND s.original_probabilities_json IS NOT NULL
                 AND s.final_probabilities_json IS NOT NULL
                 AND s.kickoff_utc IS NOT NULL
                 AND substr(s.created_at, 1, 19) <= substr(s.kickoff_utc, 1, 19)
           )
           SELECT e.fd_match_id, e.competition,
                  e.original_probabilities_json, e.final_probabilities_json,
                  g.home_goals, g.away_goals
           FROM eligible e
           JOIN grades g ON g.fd_match_id = e.fd_match_id
           WHERE e.rn = 1"""
    ).fetchall()

    observations = []
    for row in rows:
        try:
            original = json.loads(row["original_probabilities_json"])
            final = json.loads(row["final_probabilities_json"])
            if set(original) != {"H", "D", "A"} or set(final) != {"H", "D", "A"}:
                continue
            outcome = _outcome_index(int(row["home_goals"]), int(row["away_goals"]))
        except (TypeError, ValueError, json.JSONDecodeError):
            continue
        observations.append({
            "competition": row["competition"] or "?",
            "champion": [float(original["H"]), float(original["D"]), float(original["A"])],
            "challenger": [float(final["H"]), float(final["D"]), float(final["A"])],
            "outcome": outcome,
        })
    return observations


def compare_records(conn=None) -> dict[str, Any]:
    """Paired champion vs AI-assisted log loss over graded AI snapshots."""
    own_connection = conn is None
    conn = conn or db.connect()
    try:
        observations = _paired_observations(conn)
    finally:
        if own_connection:
            conn.close()

    n = len(observations)
    result: dict[str, Any] = {
        "n": n,
        "champion_logloss": None,
        "ai_assisted_logloss": None,
        "delta": None,
        "t_stat": None,
        "by_competition": [],
        "verdict": VERDICT_INSUFFICIENT,
    }
    if n == 0:
        return result

    champion_loss = -np.log(np.clip(
        np.array([obs["champion"] for obs in observations])[np.arange(n), [obs["outcome"] for obs in observations]],
        1e-12, 1.0,
    ))
    challenger_loss = -np.log(np.clip(
        np.array([obs["challenger"] for obs in observations])[np.arange(n), [obs["outcome"] for obs in observations]],
        1e-12, 1.0,
    ))

    by_competition: dict[str, dict[str, Any]] = {}
    for obs, c_loss, a_loss in zip(observations, champion_loss, challenger_loss):
        entry = by_competition.setdefault(obs["competition"], {"n": 0, "champion": 0.0, "ai": 0.0})
        entry["n"] += 1
        entry["champion"] += float(c_loss)
        entry["ai"] += float(a_loss)
    result["by_competition"] = [
        {
            "competition": competition,
            "n": entry["n"],
            "champion_logloss": entry["champion"] / entry["n"],
            "ai_logloss": entry["ai"] / entry["n"],
        }
        for competition, entry in sorted(by_competition.items())
    ]

    delta = challenger_loss - champion_loss   # negative = AI-assisted better
    mean_delta = float(delta.mean())
    result["champion_logloss"] = float(champion_loss.mean())
    result["ai_assisted_logloss"] = float(challenger_loss.mean())
    result["delta"] = mean_delta
    if n >= 2 and delta.std(ddof=1) > 0:
        result["t_stat"] = float(-mean_delta / (delta.std(ddof=1) / np.sqrt(n)))

    if n < MIN_OBSERVATIONS:
        result["verdict"] = VERDICT_INSUFFICIENT
    elif mean_delta > -MIN_GAIN:
        result["verdict"] = VERDICT_NO_GAIN
    elif (result["t_stat"] or 0.0) < MIN_T_STAT:
        result["verdict"] = VERDICT_NO_GAIN
    else:
        result["verdict"] = VERDICT_CANDIDATE
    return result


def record_evaluation(result: dict[str, Any]) -> None:
    """Append one comparison to the durable history."""
    now = datetime.now(timezone.utc).isoformat()
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO challenger_evaluations
                   (created_at, n, champion_logloss, ai_logloss, delta, t_stat,
                    verdict, by_competition_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                now, result["n"], result["champion_logloss"],
                result["ai_assisted_logloss"], result["delta"], result["t_stat"],
                result["verdict"],
                json.dumps(result["by_competition"], separators=(",", ":"), allow_nan=False),
            ),
        )


def run_challenger_evaluation(record: bool = True) -> tuple[bool, str]:
    """Evaluate champion vs AI-assisted on graded snapshots and record history."""
    result = compare_records()
    if record and result["n"] > 0:
        record_evaluation(result)
    detail = (
        f"n={result['n']} champion={result['champion_logloss']:.4f} "
        f"ai={result['ai_assisted_logloss']:.4f} delta={result['delta']:+.4f} "
        f"t={result['t_stat'] if result['t_stat'] is not None else float('nan'):.2f} "
        f"-> {result['verdict']}"
    ) if result["n"] > 0 else "no graded AI-assisted snapshots yet"
    print(f"[challenger] {detail}")
    return True, detail


def format_report(result: dict[str, Any]) -> str:
    lines = [
        f"Paired out-of-sample observations: {result['n']}",
        f"Champion log loss:     {result['champion_logloss']:.4f}" if result["n"] else "Champion log loss:     n/a",
        f"AI-assisted log loss:  {result['ai_assisted_logloss']:.4f}" if result["n"] else "AI-assisted log loss:  n/a",
        f"Delta (AI - champion): {result['delta']:+.4f}" if result["n"] else "Delta (AI - champion): n/a",
        f"t-statistic:           {result['t_stat']:.2f}" if result["t_stat"] is not None else "t-statistic:           n/a",
        f"Verdict:               {result['verdict']}",
    ]
    if result["by_competition"]:
        lines.append("")
        lines.append(f"{'competition':12} {'n':>5} {'champion':>10} {'ai':>10}")
        for entry in result["by_competition"]:
            lines.append(
                f"{entry['competition']:12} {entry['n']:5d} "
                f"{entry['champion_logloss']:10.4f} {entry['ai_logloss']:10.4f}"
            )
    return "\n".join(lines)
