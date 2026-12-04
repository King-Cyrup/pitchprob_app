"""Build this week's result and correct-score forecasts from stored predictions."""

import json
from datetime import date, datetime, time, timedelta, timezone

from config import LEAGUES
from markets_menu import top_scores
from slate import build_slate, correct_score_picks


def weekly_slate_data(conn, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    week_start = now.date() - timedelta(days=now.weekday())
    week_end = week_start + timedelta(days=7)
    start_utc = max(datetime.combine(week_start, time.min, timezone.utc), now)
    end_utc = datetime.combine(week_end, time.min, timezone.utc)
    rows = conn.execute(
        """SELECT f.fd_match_id, f.league, f.kickoff_utc, f.home, f.away,
                  p.p_home, p.p_draw, p.p_away, p.markets_json
           FROM fixtures f
           JOIN predictions p ON p.fd_match_id = f.fd_match_id
           WHERE f.status IN ('SCHEDULED', 'TIMED')
             AND f.kickoff_utc >= ? AND f.kickoff_utc < ?
             AND f.home IS NOT NULL AND f.away IS NOT NULL
             AND p.p_home IS NOT NULL AND p.p_draw IS NOT NULL AND p.p_away IS NOT NULL
           ORDER BY f.kickoff_utc, f.fd_match_id""",
        (
            start_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
            end_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        ),
    ).fetchall()

    candidates = []
    for row in rows:
        candidate = {
            "id": row["fd_match_id"],
            "league": row["league"],
            "home": row["home"],
            "away": row["away"],
            "kickoff_utc": row["kickoff_utc"],
            "probs": {
                "H": float(row["p_home"]),
                "D": float(row["p_draw"]),
                "A": float(row["p_away"]),
            },
            "top_scores": [],
        }
        if row["markets_json"]:
            try:
                markets = json.loads(row["markets_json"])
            except json.JSONDecodeError as err:
                raise ValueError(
                    f"Stored market forecast for fixture {row['fd_match_id']} is invalid."
                ) from err
            if not isinstance(markets, dict):
                raise ValueError(
                    f"Stored market forecast for fixture {row['fd_match_id']} is not an object."
                )
            score_grid = markets.get("full_grid")
            if score_grid:
                candidate["top_scores"] = top_scores(score_grid, 3)
            else:
                candidate["top_scores"] = [
                    (item["score"], float(item["p"]))
                    for item in markets.get("top_scores", [])
                    if isinstance(item, dict) and "score" in item and "p" in item
                ][:3]
        candidates.append(candidate)

    result_slate = build_slate(candidates)
    score_slate = correct_score_picks(candidates)
    for item in result_slate["picks"] + score_slate["picks"]:
        competition = LEAGUES.get(item["league"], {})
        item["league_name"] = competition.get("name", item["league"])
        item["league_emblem_url"] = competition.get("emblem_url")

    return {
        "week_start": week_start.isoformat(),
        "week_end": (week_end - timedelta(days=1)).isoformat(),
        "result_slate": result_slate,
        "correct_score_slate": score_slate,
    }
