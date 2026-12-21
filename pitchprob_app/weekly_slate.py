"""Build this week's result and correct-score forecasts from stored predictions."""

import json
from datetime import date, datetime, time, timedelta, timezone

from config import LEAGUES
from markets_menu import top_scores
from slate import build_slate, correct_score_picks


def _head_to_head_record(pick: dict, meetings: list[dict]) -> dict:
    cutoff = pick["kickoff_utc"][:10]
    relevant = [
        meeting for meeting in meetings
        if meeting["match_date"] < cutoff
        and {meeting["home"], meeting["away"]} == {pick["home"], pick["away"]}
    ][:5]
    home_wins = draws = away_wins = 0
    for meeting in relevant:
        if meeting["home"] == pick["home"]:
            home_goals, away_goals = meeting["home_goals"], meeting["away_goals"]
        else:
            home_goals, away_goals = meeting["away_goals"], meeting["home_goals"]
        if home_goals > away_goals:
            home_wins += 1
        elif home_goals < away_goals:
            away_wins += 1
        else:
            draws += 1
    return {
        "meetings": len(relevant),
        "home_wins": home_wins,
        "draws": draws,
        "away_wins": away_wins,
    }


def _add_head_to_head_records(conn, picks: list[dict]) -> None:
    pairs = {
        (pick["league"], *sorted((pick["home"], pick["away"])))
        for pick in picks
    }
    if not pairs:
        return

    conditions = []
    params = []
    for league, first_team, second_team in sorted(pairs):
        conditions.append(
            "(league = ? AND ((home = ? AND away = ?) OR (home = ? AND away = ?)))"
        )
        params.extend((league, first_team, second_team, second_team, first_team))
    rows = conn.execute(
        "SELECT league, match_date, home, away, home_goals, away_goals "
        "FROM matches WHERE " + " OR ".join(conditions) + " ORDER BY match_date DESC",
        params,
    ).fetchall()
    meetings_by_pair: dict[tuple[str, frozenset[str]], list[dict]] = {}
    for row in rows:
        key = (row["league"], frozenset((row["home"], row["away"])))
        meetings_by_pair.setdefault(key, []).append(dict(row))

    for pick in picks:
        pair = (pick["league"], frozenset((pick["home"], pick["away"])))
        pick["h2h"] = _head_to_head_record(pick, meetings_by_pair.get(pair, []))


def weekly_slate_data(conn, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    week_start = now.date() - timedelta(days=now.weekday())
    week_end = week_start + timedelta(days=7)
    start_utc = max(datetime.combine(week_start, time.min, timezone.utc), now)
    end_utc = datetime.combine(week_end, time.min, timezone.utc)
    rows = conn.execute(
        """SELECT f.fd_match_id, f.league, f.kickoff_utc, f.home, f.away,
                  home_crest.crest_url AS home_crest, away_crest.crest_url AS away_crest,
                  p.p_home, p.p_draw, p.p_away, p.markets_json
           FROM fixtures f
           LEFT JOIN team_crests home_crest
             ON home_crest.league = f.league AND home_crest.team_fd = f.home_fd
           LEFT JOIN team_crests away_crest
             ON away_crest.league = f.league AND away_crest.team_fd = f.away_fd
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
            "home_crest": row["home_crest"],
            "away_crest": row["away_crest"],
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
    _add_head_to_head_records(conn, result_slate["picks"] + score_slate["picks"])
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
