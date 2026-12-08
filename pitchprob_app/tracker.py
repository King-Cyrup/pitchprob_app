"""Prediction tracking summaries and evidence-based pattern detection."""

import math
from collections import defaultdict


def wilson_interval(hits: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Approximate 95% Wilson interval for a proportion."""
    if n <= 0:
        return (0.0, 0.0)
    proportion = hits / n
    denominator = 1 + z * z / n
    centre = (proportion + z * z / (2 * n)) / denominator
    half_width = z * math.sqrt(proportion * (1 - proportion) / n + z * z / (4 * n * n)) / denominator
    return (max(0.0, centre - half_width), min(1.0, centre + half_width))


def tracker_summary(conn) -> dict:
    """Summarize live graded forecasts by league and model version."""
    rows = conn.execute(
        """SELECT f.league, f.kickoff_utc, f.home, f.away,
                  COALESCE(s.p_home, p.p_home) AS p_home,
                  COALESCE(s.p_draw, p.p_draw) AS p_draw,
                  COALESCE(s.p_away, p.p_away) AS p_away,
                  g.outcome, g.logloss_1x2, g.base_logloss_1x2,
                  g.brier_1x2, g.rps_1x2, g.model_version
           FROM grades g
           JOIN fixtures f ON f.fd_match_id = g.fd_match_id
           LEFT JOIN forecast_snapshots s ON s.fd_match_id = g.fd_match_id
             AND s.created_at = (
               SELECT s.created_at FROM forecast_snapshots s
               WHERE s.fd_match_id = g.fd_match_id
                 AND s.created_at <= f.kickoff_utc
               ORDER BY s.created_at DESC LIMIT 1
             )
           LEFT JOIN predictions p ON p.fd_match_id = g.fd_match_id
           ORDER BY f.kickoff_utc"""
    ).fetchall()

    n = len(rows)
    if not n:
        return {
            "n": 0,
            "snapshots": conn.execute("SELECT COUNT(*) FROM forecast_snapshots").fetchone()[0],
            "pattern_status": "No graded live forecasts",
            "model_versions": [],
            "league_breakdown": [],
            "confidence_bands": [],
            "market_status": [],
            "patterns": [],
        }

    def brier(row):
        if row["brier_1x2"] is not None:
            return float(row["brier_1x2"])
        probs = (row["p_home"], row["p_draw"], row["p_away"])
        actual = [1.0 if outcome == row["outcome"] else 0.0
                  for outcome in ("H", "D", "A")]
        return sum((float(prob) - outcome) ** 2 for prob, outcome in zip(probs, actual)) / 3

    model_groups = defaultdict(list)
    league_groups = defaultdict(list)
    for row in rows:
        model = row["model_version"] or "dc"
        model_groups[model].append(row)
        league_groups[row["league"]].append(row)

    def group_summary(group_rows):
        hits = 0
        logloss = []
        baseline = []
        for row in group_rows:
            probs = {"H": row["p_home"], "D": row["p_draw"], "A": row["p_away"]}
            hits += int(max(probs, key=probs.get) == row["outcome"])
            logloss.append(float(row["logloss_1x2"]))
            baseline.append(float(row["base_logloss_1x2"]))
        count = len(group_rows)
        low, high = wilson_interval(hits, count)
        return {
            "n": count,
            "pick_rate": hits / count,
            "pick_rate_interval": [low, high],
            "avg_logloss": sum(logloss) / count,
            "avg_baseline_logloss": sum(baseline) / count,
            "avg_brier": sum(brier(row) for row in group_rows) / count,
        }

    model_versions = [{"model_version": name, **group_summary(items)}
                      for name, items in sorted(model_groups.items())]
    league_breakdown = [{"league": name, **group_summary(items)}
                        for name, items in sorted(league_groups.items())]

    confidence_bands = []
    for low in (0.30, 0.40, 0.50, 0.60, 0.70):
        high = 1.01 if low == 0.70 else low + 0.10
        band_rows = []
        confidence_sum = 0.0
        for row in rows:
            probs = {"H": row["p_home"], "D": row["p_draw"], "A": row["p_away"]}
            confidence = max(probs.values())
            if low <= confidence < high:
                band_rows.append(row)
                confidence_sum += confidence
        if band_rows:
            summary = group_summary(band_rows)
            confidence_bands.append({
                "from": low,
                "to": min(high, 1.0),
                "n": len(band_rows),
                "avg_confidence": confidence_sum / len(band_rows),
                "hit_rate": summary["pick_rate"],
                "hit_rate_interval": summary["pick_rate_interval"],
            })

    market_status = []
    for market in ("over15", "over25", "btts"):
        loss_column = {
            "over15": "logloss_over15",
            "over25": "logloss_over25",
            "btts": "logloss_btts",
        }[market]
        market_rows = conn.execute(
            f"""SELECT COUNT(*) AS n, AVG({loss_column}) AS avg_loss
                FROM grades WHERE {loss_column} IS NOT NULL"""
        ).fetchone()
        if market_rows["n"]:
            market_status.append({
                "market": market,
                "n": market_rows["n"],
                "avg_logloss": float(market_rows["avg_loss"]),
                "status": "validated" if market_rows["n"] >= 200 else "experimental",
            })
        else:
            market_status.append({"market": market, "n": 0, "status": "unavailable"})

    patterns = []
    for band in confidence_bands:
        if band["n"] >= 30:
            patterns.append({
                "type": "confidence-calibration",
                "band": f"{band['from']:.0%}-{band['to']:.0%}",
                "n": band["n"],
                "observation": (
                    f"The top pick hit {band['hit_rate']:.1%}; "
                    f"average confidence was {band['avg_confidence']:.1%}."
                ),
                "interval": band["hit_rate_interval"],
            })

    return {
        "n": n,
        "snapshots": conn.execute("SELECT COUNT(*) FROM forecast_snapshots").fetchone()[0],
        "pattern_status": "Patterns shown below are descriptive; require an out-of-sample holdout before adoption.",
        "model_versions": model_versions,
        "league_breakdown": league_breakdown,
        "confidence_bands": confidence_bands,
        "market_status": market_status,
        "patterns": patterns,
    }
