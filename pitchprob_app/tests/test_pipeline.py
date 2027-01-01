"""End-to-end test with invented data. Run with:  python -m pytest -q"""
import json
import os
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import config, db, modeling, names, predict, evaluate, sync_fixtures, load_history, report, tracker  # noqa: E402
import eligibility, ensemble, recalibrate, decide, ai_client, ai_intelligence, sportmonks, decision_engine  # noqa: E402

TEAMS = ["Man City", "Man United", "Arsenal", "Chelsea", "Liverpool", "Tottenham", "Newcastle", "Wolves",
         "Brighton", "Everton", "Fulham", "Leeds", "Nott'm Forest", "West Ham", "Aston Villa", "Brentford",
         "Burnley", "Sunderland", "Bournemouth", "Crystal Palace"]


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DATA_DIR", tmp_path)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "t.db")
    monkeypatch.setattr(modeling, "MODELS_DIR", tmp_path / "models")
    monkeypatch.setattr(names, "ALIASES_PATH", tmp_path / "aliases.csv")
    db.init_db()
    return tmp_path


def make_history(today: date, current_pairs: int = 150) -> pd.DataFrame:
    rng = np.random.default_rng(7)
    att, dfn = rng.normal(0, .25, 20), rng.normal(0, .25, 20)
    rows, start_year = [], int(config.season_label(today)[:4])
    for sy in range(start_year - 3, start_year + 1):
        pairs = [(i, j) for i in range(20) for j in range(20) if i != j]
        rng.shuffle(pairs)
        if sy == start_year:
            pairs = pairs[:current_pairs]
        d0 = date(sy, 8, 10)
        for k, (i, j) in enumerate(pairs):
            d = d0 + timedelta(days=k * 280 // len(pairs) if sy < start_year else k * 2 // 3)
            rows.append(dict(season=f"{sy}-{sy + 1}", match_date=d.isoformat(), home=TEAMS[i], away=TEAMS[j],
                             home_goals=int(rng.poisson(np.exp(.35 + att[i] - dfn[j]))),
                             away_goals=int(rng.poisson(np.exp(.1 + att[j] - dfn[i])))))
    return pd.DataFrame(rows)


def store(df: pd.DataFrame):
    with db.connect() as conn:
        conn.executemany("INSERT INTO matches (league, season, match_date, home, away, home_goals, away_goals) VALUES ('PL', ?, ?, ?, ?, ?, ?)",
                         [(r.season, r.match_date, r.home, r.away, r.home_goals, r.away_goals) for r in df.itertuples()])


def test_metrics():
    assert modeling.log_loss(1.0) == pytest.approx(0.0, abs=1e-9)
    assert modeling.log_loss(0.5) == pytest.approx(0.6931, abs=1e-3)
    assert modeling.rps_1x2((1.0, 0.0, 0.0), "H") == pytest.approx(0.0)
    assert modeling.rps_1x2((0.0, 0.0, 1.0), "H") == pytest.approx(1.0)  # worst case
    assert modeling.rps_1x2((1/3, 1/3, 1/3), "D") == pytest.approx(1/9)   # hand-calculated: 0.5*((1/3)^2+(1/3)^2)
    assert modeling.brier_1x2((1.0, 0.0, 0.0), "H") == pytest.approx(0.0)


def test_backtest_schema_migrates_to_keep_multiple_model_versions(env):
    with db.connect() as conn:
        conn.execute("DROP TABLE backtest")
        conn.execute(
            """CREATE TABLE backtest (
                   competition TEXT NOT NULL,
                   match_date TEXT NOT NULL,
                   home TEXT NOT NULL,
                   away TEXT NOT NULL,
                   actual_home INTEGER NOT NULL,
                   actual_away INTEGER NOT NULL,
                   forecast_json TEXT NOT NULL,
                   created_at TEXT NOT NULL,
                   model_version TEXT NOT NULL DEFAULT 'dc',
                   PRIMARY KEY (competition, match_date, home, away)
               )"""
        )
        conn.execute(
            """INSERT INTO backtest
               (competition, match_date, home, away, actual_home, actual_away,
                forecast_json, created_at, model_version)
               VALUES ('PL', '2026-01-01', 'A', 'B', 1, 0, '{}', 'now', 'dc')"""
        )

    db.init_db()

    with db.connect() as conn:
        conn.execute(
            """INSERT INTO backtest
               (competition, match_date, home, away, actual_home, actual_away,
                forecast_json, created_at, model_version)
               VALUES ('PL', '2026-01-01', 'A', 'B', 1, 0, '{}', 'now', 'dc_elo50')"""
        )
        rows = conn.execute(
            "SELECT model_version FROM backtest ORDER BY model_version"
        ).fetchall()
    assert [row["model_version"] for row in rows] == ["dc", "dc_elo50"]


def test_no_pick_and_ensemble_are_normalized():
    uncertain = eligibility.classify(
        {"H": 0.38, "D": 0.34, "A": 0.28},
        thresholds=(0.60, 0.12),
    )
    assert uncertain["classification"] == "NO PICK"
    assert uncertain["pick"] is None

    goals = np.array([[0.6, 0.25, 0.15]])
    elo = np.array([[0.35, 0.30, 0.35]])
    blended = ensemble.normalized_weighted_average(goals, elo, 0.5)
    assert blended.sum(axis=1) == pytest.approx([1.0])
    assert ensemble.model_agreement(goals, elo) > 0.0


def test_challenger_combination_requires_500_matches_and_positive_gain():
    rng = np.random.default_rng(31)
    champion = rng.dirichlet([2.0, 1.5, 1.2], size=600)
    challenger = rng.dirichlet([2.2, 1.4, 1.1], size=600)
    outcomes = rng.integers(0, 3, size=600)

    learned = ensemble.learn_weight(champion, challenger, outcomes)
    assert learned["eligible"] is True
    assert learned["n"] == 600
    assert 0.0 <= learned["weight"] <= 1.0

    rejected = ensemble.apply_validated_weight(
        champion,
        challenger,
        learned,
        {"n": 499, "gain": 0.003, "low": 0.001},
    )
    np.testing.assert_array_equal(rejected, champion)

    small = champion[:499]
    small_learned = ensemble.learn_weight(small, challenger[:499], outcomes[:499])
    assert small_learned["eligible"] is False


def test_champion_challenger_promotion_requires_500_matches():
    assert decide.decide({"n": 499, "low": 0.001, "gain": 0.003}) != "adopt"
    assert decide.decide({"n": 500, "low": 0.001, "gain": 0.003}) == "adopt"


def test_decision_engine_is_conservative_and_caps_ai_adjustments():
    model = {"H": 0.55, "D": 0.20, "A": 0.25}
    missing_context = {
        "modules": {
            "injury": {"status": "unavailable"},
            "lineup": {"status": "unavailable"},
        }
    }
    ai = {
        "recommendation": "propose_adjustment",
        "suggested_adjustment": {"H": 0.38, "D": 0.37, "A": 0.25},
    }
    blocked = decision_engine.validate_decision(
        model_probabilities=model,
        ai_analysis=ai,
        context=missing_context,
        model_agreement=1.0,
        validated_combination={"eligible": True, "weight": 0.5},
    )
    assert blocked["no_pick"] is True
    assert blocked["adjustment_applied"] is False
    assert blocked["final_probabilities"] == {"H": 0.55, "D": 0.20, "A": 0.25}

    complete_context = {
        "modules": {
            "injury": {"status": "available"},
            "lineup": {"status": "available"},
        }
    }
    applied = decision_engine.validate_decision(
        model_probabilities=model,
        ai_analysis=ai,
        context=complete_context,
        model_agreement=0.75,
        validated_combination={"eligible": True, "weight": 0.5},
        max_adjustment=0.05,
    )
    assert applied["no_pick"] is False
    assert applied["adjustment_applied"] is True
    assert abs(applied["final_probabilities"]["H"] - model["H"]) <= 0.05 + 1e-9
    assert sum(applied["final_probabilities"].values()) == pytest.approx(1.0)

    disagreed = decision_engine.validate_decision(
        model_probabilities=model,
        ai_analysis=ai,
        context=complete_context,
        model_agreement=0.39,
        validated_combination={"eligible": True, "weight": 0.5},
    )
    assert disagreed["no_pick"] is True


def test_openrouter_client_requires_secret_and_validates_structured_output(env):
    client = ai_client.OpenRouterClient(api_key="", daily_limit=22, monthly_limit_usd=5)
    with pytest.raises(ai_client.AIConfigurationError):
        client.check_ready()

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return {
                "choices": [
                    {"message": {"content": json.dumps({
                        "match_id": "7101",
                        "analysis_timestamp": "2026-10-30T12:00:00Z",
                        "evidence_summary": "The model probabilities are based on local data.",
                        "supporting_factors": ["Recent form"],
                        "challenging_factors": [],
                        "draw_observations": "No verified draw-specific evidence.",
                        "missing_or_uncertain": ["Confirmed lineup"],
                        "suggested_adjustment": None,
                        "adjustment_explanation": "No verified evidence supports a change.",
                        "analysis_confidence": "low",
                        "source_references": [],
                        "recommendation": "retain",
                    })}}
                ],
                "usage": {
                    "prompt_tokens": 200,
                    "completion_tokens": 100,
                    "prompt_tokens_details": {"cached_tokens": 50},
                    "cost": 0.0012,
                },
            }

    class FakeSession:
        @staticmethod
        def post(*args, **kwargs):
            return FakeResponse()

    client = ai_client.OpenRouterClient(
        api_key="test-secret",
        daily_limit=22,
        monthly_limit_usd=5,
        session=FakeSession(),
    )
    context = {"match_id": "7101", "model_probabilities": {"H": 0.48, "D": 0.27, "A": 0.25}}

    first = client.analyze_match(context)
    second = client.analyze_match(context)

    assert first["recommendation"] == "retain"
    assert second == first
    with db.connect() as conn:
        usage = conn.execute(
            "SELECT success, input_tokens, output_tokens, estimated_cost_usd FROM api_usage"
        ).fetchall()
    assert len(usage) == 1
    assert usage[0]["success"] == 1
    assert usage[0]["input_tokens"] == 200
    assert usage[0]["output_tokens"] == 100
    assert abs(usage[0]["estimated_cost_usd"] - 0.0012) < 1e-9


def test_ai_intelligence_context_is_cutoff_safe_and_marks_missing_data(env):
    kickoff = "2026-10-30T15:00:00Z"
    forecast_created = "2026-10-29T12:00:00Z"
    season = "2026-2027"
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status,
                home_fd, away_fd, home, away, updated_at)
               VALUES (8101, 'PL', ?, ?, 'TIMED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)""",
            (season, kickoff, forecast_created),
        )
        conn.execute(
            """INSERT INTO predictions
               (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                p_over25, p_btts, xg_home, xg_away, model_version)
               VALUES (8101, ?, ?, 0.48, 0.27, 0.25, 0.55, 0.52, 1.7, 1.1, 'dc')""",
            (forecast_created, forecast_created),
        )
        conn.executemany(
            """INSERT INTO matches
               (league, season, match_date, home, away, home_goals, away_goals)
               VALUES ('PL', ?, ?, ?, ?, ?, ?)""",
            [
                (season, "2026-10-20", "Arsenal", "Chelsea", 2, 1),
                (season, "2026-10-31", "Chelsea", "Arsenal", 3, 0),
            ],
        )

    context = ai_intelligence.build_match_context(8101)

    assert context["forecast_cutoff"] == forecast_created
    assert context["data_quality"]["forecast_cutoff_respected"] is True
    assert [item["date"] for item in context["modules"]["form"]["home"]] == ["2026-10-20"]
    assert context["modules"]["injury"]["status"] == "unavailable"
    assert context["modules"]["lineup"]["status"] == "unavailable"
    assert context["modules"]["tactical"]["status"] == "unavailable"

    class FakeAI:
        @staticmethod
        def analyze_match(payload):
            return {
                "match_id": payload["match_id"],
                "analysis_timestamp": forecast_created,
                "evidence_summary": "The available evidence is limited to pre-cutoff local history.",
                "supporting_factors": ["Pre-cutoff recent form"],
                "challenging_factors": [],
                "draw_observations": "No verified draw-specific external evidence.",
                "missing_or_uncertain": payload["missing_or_uncertain"],
                "suggested_adjustment": None,
                "adjustment_explanation": "No verified evidence supports an adjustment.",
                "analysis_confidence": "low",
                "source_references": [],
                "recommendation": "retain",
            }

    result = ai_intelligence.analyze_match(8101, client=FakeAI())
    assert result["analysis"]["recommendation"] == "retain"
    with db.connect() as conn:
        row = conn.execute(
            "SELECT status, context_json, analysis_json FROM ai_analyses "
            "WHERE fd_match_id = 8101"
        ).fetchone()
    assert row["status"] == "completed"
    assert json.loads(row["context_json"])["forecast_cutoff"] == forecast_created


def test_sportmonks_normalizes_fixture_evidence_and_checks_configuration(env):
    client = sportmonks.SportMonksClient(api_key="")
    with pytest.raises(sportmonks.SportMonksConfigurationError):
        client.check_ready()

    payload = {
        "data": {
            "id": 19146701,
            "league_id": 501,
            "season_id": 23690,
            "name": "Celtic vs Kilmarnock",
            "starting_at": "2026-10-30 15:00:00",
            "starting_at_timestamp": 1790838000,
            "participants": [
                {"id": 9, "name": "Celtic", "short_name": "CEL"},
                {"id": 10, "name": "Kilmarnock", "short_name": "KIL"},
            ],
            "sidelined": [
                {
                    "participant_id": 9,
                    "player_id": 37286732,
                    "player": {"common_name": "Oscar", "display_name": "Oscar Bobb"},
                    "type": {"name": "Hamstring Injury"},
                    "sideline": {
                        "category": "injury",
                        "start_date": "2026-10-20",
                        "end_date": "2026-11-10",
                    },
                }
            ],
            "lineups": [
                {
                    "participant_id": 9,
                    "player_id": 123,
                    "player": {"display_name": "Starting Player"},
                    "position": "Forward",
                    "type": "starting",
                }
            ],
        }
    }
    normalized = sportmonks.normalize_fixture(payload)

    assert normalized["fixture_id"] == 19146701
    assert normalized["participants"][0]["name"] == "Celtic"
    assert normalized["unavailable"][0]["status"] == "Hamstring Injury"
    assert normalized["lineups"][0]["player_name"] == "Starting Player"
    assert normalized["data_quality"]["lineups_available"] is True


def _espn_scoreboard_payload():
    return {
        "leagues": [{"slug": "eng.1"}],
        "events": [
            {
                "id": "401879185",
                "date": "2027-01-02T15:00Z",
                "name": "Chelsea at Arsenal",
                "competitions": [
                    {
                        "id": "401879185",
                        "date": "2027-01-02T15:00Z",
                        "status": {"type": {"state": "pre"}},
                        "competitors": [
                            {"homeAway": "home", "id": "1",
                             "team": {"displayName": "Arsenal", "shortDisplayName": "Arsenal"}},
                            {"homeAway": "away", "id": "2",
                             "team": {"displayName": "Chelsea", "shortDisplayName": "Chelsea"}},
                        ],
                    }
                ],
            }
        ],
    }


def test_espn_client_maps_leagues_and_shapes_events(env):
    import espn

    class FakeResponse:
        status_code = 200

        @staticmethod
        def json():
            return _espn_scoreboard_payload()

    class FakeSession:
        calls = []

        @staticmethod
        def get(url, params=None, timeout=None):
            FakeSession.calls.append((url, params))
            return FakeResponse()

    client = espn.ESPNClient(session=FakeSession())
    client.check_ready()  # keyless: must not raise

    start = date(2027, 1, 2)
    payload = client.get_fixtures_between(start, start, league_codes=["PL", "CL"])

    # CL has no espn_slug -> skipped; PL scoreboard requested once.
    assert all("eng.1" in url for url, _ in FakeSession.calls)
    assert all("ita.1" not in url for url, _ in FakeSession.calls)
    item = payload["data"][0]
    assert item["id"] == "401879185"
    assert item["league"] == "PL"
    assert item["name"] == "Arsenal vs Chelsea"
    assert item["starting_at_timestamp"] == int(
        datetime(2027, 1, 2, 15, 0, tzinfo=timezone.utc).timestamp()
    )
    assert [p["name"] for p in item["participants"]] == ["Arsenal", "Chelsea"]
    # The scoreboard itself is cached for the day (second call hits the cache).
    payload2 = client.get_fixtures_between(start, start, league_codes=["PL"])
    assert payload2["data"] == payload["data"]
    assert len(FakeSession.calls) == 1


def test_espn_builds_evidence_item_and_normalizes(env):
    import espn

    item = {
        "id": "401879185",
        "league": "PL",
        "name": "Arsenal vs Chelsea",
        "home_team": "Arsenal",
        "away_team": "Chelsea",
        "starting_at": "2027-01-02T15:00:00+00:00",
        "starting_at_timestamp": 1799046000,
        "form": {"home": "WWDWL", "away": "LDWWL"},
        "participants": [
            {"id": "1", "name": "Arsenal", "short_name": "Arsenal"},
            {"id": "2", "name": "Chelsea", "short_name": "Chelsea"},
        ],
    }
    summary = {
        "odds": [
            {
                "provider": {"name": "DraftKings"},
                "details": "ARS -525",
                "overUnder": 3.5,
                "homeTeamOdds": {"moneyLine": -525},
                "drawOdds": {"moneyLine": 600},
                "awayTeamOdds": {"moneyLine": 1100},
            }
        ],
        "lastFiveGames": [
            {"team": {"id": "1", "displayName": "Arsenal"},
             "events": [
                 {"gameResult": "W", "score": "2-0", "atVs": None,
                  "opponent": {"displayName": "Tottenham Hotspur"},
                  "gameDate": "2026-12-06T16:30Z"},
             ]},
        ],
        "seasonseries": [
            {"type": "head-to-head", "summary": "ARS leads series 4-1",
             "shortSummary": "Last 5 Matchups"},
        ],
        "rosters": [
            {"homeAway": "home", "team": {"id": "1", "displayName": "Arsenal"},
             "roster": [
                 {"starter": True, "athlete": {"id": "10", "displayName": "Player One"},
                  "position": {"displayName": "Forward"}},
                 {"starter": False, "athlete": {"id": "11", "displayName": "Player Three"},
                  "position": {"displayName": "Midfielder"}},
             ]},
            {"homeAway": "away", "team": {"id": "2", "displayName": "Chelsea"}, "roster": []},
        ]
    }
    injuries_payload = {
        "injuries": [
            {"team": {"id": "2", "displayName": "Chelsea"},
             "injuries": [{"athlete": {"id": "20", "displayName": "Player Two"}, "status": "Out"}]},
            {"team": {"id": "9", "displayName": "Liverpool"},
             "injuries": [{"athlete": {"id": "30", "displayName": "Not Our Player"}, "status": "Out"}]},
        ]
    }

    enriched = espn.build_evidence_item(
        item,
        summary,
        injuries_payload,
        team_records={
            "1": {"gamesPlayed": 17.0, "points": 38.0, "homeGamesPlayed": 8.0,
                  "homeWins": 7.0, "homeTies": 0.0, "homeLosses": 1.0,
                  "awayGamesPlayed": 9.0, "awayWins": 4.0},
            "2": {"gamesPlayed": 17.0, "points": 26.0, "homeGamesPlayed": 9.0,
                  "homeWins": 3.0, "awayGamesPlayed": 8.0},
        },
        standings_rows={
            "arsenal": {"rank": 1.0, "points": 38.0, "ppg": 2.24, "gamesPlayed": 17.0},
            "chelsea": {"rank": 4.0, "points": 26.0, "ppg": 1.53, "gamesPlayed": 17.0},
        },
    )
    # Only the two participating teams' evidence is included.
    assert [p["player_name"] for p in enriched["lineups"]] == ["Player One", "Player Three"]
    assert [u["player_name"] for u in enriched["sidelined"]] == ["Player Two"]
    assert enriched["sidelined"][0]["status"] == "Out"
    assert enriched["lineups"][0]["type"] == "starter"
    assert enriched["lineups"][1]["type"] == "substitute"

    # Market odds: implied probabilities with the bookmaker's overround removed.
    # home -525 -> 525/625, draw +600 -> 100/700, away +1100 -> 100/1200.
    assert enriched["odds"]["provider"] == "DraftKings"
    assert enriched["odds"]["implied_probabilities"]["H"] == pytest.approx(0.7878, abs=1e-3)
    assert enriched["odds"]["implied_probabilities"]["D"] == pytest.approx(0.1339, abs=1e-3)
    assert enriched["odds"]["implied_probabilities"]["A"] == pytest.approx(0.0782, abs=1e-3)
    assert enriched["team_form"] == {"home": "WWDWL", "away": "LDWWL"}
    assert enriched["last_five"]["home"][0]["result"] == "W"
    assert enriched["last_five"]["home"][0]["venue"] == "home"
    assert enriched["h2h_series"]["summary"] == "ARS leads series 4-1"
    assert enriched["records"]["home"]["homeWins"] == 7.0
    assert enriched["standings"]["home"]["rank"] == 1.0

    normalized = espn.normalize_fixture({"data": enriched})
    assert normalized["provider"] == "espn"
    assert normalized["fixture_id"] == "401879185"
    assert normalized["participants"][0]["name"] == "Arsenal"
    assert normalized["unavailable"][0]["player_name"] == "Player Two"
    assert normalized["lineups"][0]["player_name"] == "Player One"
    assert normalized["odds"]["implied_probabilities"]["H"] == pytest.approx(0.7878, abs=1e-3)
    assert normalized["team_form"] == enriched["team_form"]
    assert normalized["records"]["home"]["points"] == 38.0
    assert normalized["standings"]["away"]["rank"] == 4.0
    assert normalized["data_quality"] == {
        "sidelined_available": True,
        "lineups_available": True,
        "participants_available": True,
        "odds_available": True,
        "records_available": True,
        "standings_available": True,
    }
    assert normalized["source_fetched_at"]


def test_sportmonks_context_integration(env):
    evidence_data = {
        "provider": "espn",
        "unavailable": [
            {"player_name": "Striker A", "status": "Knee Injury"}
        ],
        "lineups": [
            {"player_name": "Midfielder B", "type": "starting"}
        ],
        "source_fetched_at": "2026-10-29T10:00:00Z",
    }
    context = ai_intelligence.match_intelligence(
        match_id=9201,
        competition="PL",
        kickoff="2026-10-30T15:00:00Z",
        forecast_cutoff="2026-10-29T12:00:00Z",
        home="Arsenal",
        away="Chelsea",
        model_probabilities={"H": 0.5, "D": 0.25, "A": 0.25},
        model_goals={"xg_home": 1.5, "xg_away": 1.0, "p_over25": 0.5, "p_btts": 0.5},
        model_version="dc",
        feature_version="dc-v1",
        form_home=[],
        form_away=[],
        h2h=[],
        evidence_data=evidence_data,
    )

    assert context["modules"]["injury"]["status"] == "available"
    assert context["modules"]["injury"]["unavailable_players"][0]["player_name"] == "Striker A"
    assert context["modules"]["lineup"]["status"] == "available"
    assert context["modules"]["lineup"]["lineup_players"][0]["player_name"] == "Midfielder B"
    assert "ESPN" in context["modules"]["injury"]["source"]
    assert "injury availability" not in context["missing_or_uncertain"]
    assert "confirmed lineups" not in context["missing_or_uncertain"]


def test_multiclass_calibration_normalizes_probabilities():
    rng = np.random.default_rng(11)
    raw = rng.dirichlet([2.0, 1.5, 1.2], size=600)
    outcomes = np.array([
        int(np.argmax(row) if rng.random() < 0.75 else rng.integers(0, 3))
        for row in raw
    ])
    calibrated = recalibrate.MulticlassCalibrator().fit(raw[:400], outcomes[:400]).transform(raw[400:])
    assert calibrated.shape == (200, 3)
    assert calibrated.sum(axis=1) == pytest.approx(np.ones(200), abs=1e-8)


def test_wilson_interval_and_empty_tracker(env):
    low, high = tracker.wilson_interval(50, 100)
    assert 0.40 < low < 0.50 and 0.50 < high < 0.60
    with db.connect() as conn:
        summary = tracker.tracker_summary(conn)
    assert summary["n"] == 0
    assert summary["snapshots"] == 0
    assert summary["patterns"] == []


def test_home_advantage_and_spread_calibration():
    class FakeModel:
        _params = np.array([1.0, 0.9, 0.8, 0.5])

    rows = [
        {"p_home": 0.45, "p_draw": 0.35, "p_away": 0.20, "pick_hit": True, "outcome": "H"},
        {"p_home": 0.46, "p_draw": 0.34, "p_away": 0.20, "pick_hit": False, "outcome": "D"},
        {"p_home": 0.44, "p_draw": 0.33, "p_away": 0.23, "pick_hit": True, "outcome": "H"},
    ]
    assert modeling.home_advantage(model=FakeModel()) == pytest.approx(0.8)
    bands = report.calibration_by_spread(rows)
    assert sum(item["n"] for item in bands) == 3
    assert sum(item["hit_rate"] * item["n"] for item in bands) / 3 == pytest.approx(2 / 3)


def test_fixture_days_grouping():
    from app import _fixture_days

    today = date(2026, 10, 30)
    fixtures = [
        {"kickoff_utc": "2026-10-30T12:00:00Z", "league": "BL1"},
        {"kickoff_utc": "2026-10-30T14:00:00Z", "league": "FL1"},
        {"kickoff_utc": "2026-10-30T16:00:00Z", "league": "CL"},
        {"kickoff_utc": "2026-10-31T12:00:00Z", "league": "PL"},
        {"kickoff_utc": "2026-11-06T12:00:00Z", "league": "SA"},
    ]

    days = _fixture_days(fixtures, today)

    assert len(days) == 7
    assert [day["label"] for day in days[:4]] == ["Today", "Tomorrow", "Sun", "Mon"]
    assert [league["code"] for league in days[0]["leagues"]] == ["FL1", "BL1", "CL"]
    assert days[0]["leagues"][-1]["name"] == "Champions League"
    assert days[0]["leagues"][-1]["emblem_url"] == "https://crests.football-data.org/CL.png"
    assert [league["code"] for league in days[1]["leagues"]] == ["PL"]
    assert all(league["code"] != "SA" for day in days for league in day["leagues"])


def test_champions_league_uses_bundled_model_team_names(env, monkeypatch):
    class FakeModel:
        teams = ["Real Madrid", "Paris Saint-Germain"]

    monkeypatch.setattr(sync_fixtures, "load_model", lambda league: (FakeModel(), "trained"))
    with db.connect() as conn:
        names = sync_fixtures._model_names(conn, "CL")

    assert names == {"Real Madrid", "Paris Saint-Germain"}


def test_champions_league_fixture_renders_in_app(env, monkeypatch):
    kickoff = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT15:00:00Z")
    season = config.season_label(datetime.now(timezone.utc).date())
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures VALUES
               (7001, 'CL', ?, ?, 'TIMED', 'Real Madrid', 'Arsenal FC',
                'Real Madrid', 'Arsenal FC', ?)""",
            (season, kickoff, kickoff),
        )
        conn.executemany(
            "INSERT INTO team_crests VALUES ('CL', ?, ?, ?)",
            [
                ("Real Madrid", "https://crests.football-data.org/86.svg", kickoff),
                ("Arsenal FC", "https://crests.football-data.org/57.svg", kickoff),
            ],
        )

    from fastapi.testclient import TestClient
    import app as webapp
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    response = TestClient(webapp.app).get("/")

    assert response.status_code == 200
    assert "Champions League" in response.text
    assert "Real Madrid" in response.text and "Arsenal FC" in response.text
    assert "A statistical model trained on years of match results." in response.text
    assert "Times in UTC" in response.text
    assert 'src="https://crests.football-data.org/CL.png"' in response.text
    assert 'src="https://crests.football-data.org/86.svg"' in response.text


def test_nextjs_api_contracts(env, monkeypatch):
    from fastapi.testclient import TestClient
    import app as webapp

    monkeypatch.delenv("APP_PASSWORD", raising=False)
    kickoff = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%dT15:00:00Z")
    season = config.season_label(datetime.now(timezone.utc).date())
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures VALUES
               (7101, 'PL', ?, ?, 'FINISHED', 'Arsenal FC', 'Chelsea FC',
                'Arsenal', 'Chelsea', ?)""",
            (season, kickoff, kickoff),
        )
        conn.execute(
            """INSERT INTO predictions
               (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                p_over25, p_btts, xg_home, xg_away, markets_json)
               VALUES (7101, ?, ?, 0.48, 0.27, 0.25, 0.55, 0.52, 1.7, 1.1, ?)""",
            (kickoff, kickoff, json.dumps({
                "over": {"0.5": 1.0, "1.5": 1.0, "2.5": 0.55, "3.5": 0.05, "4.5": 0.0},
                "btts": 0.52, "top_scores": [{"score": "1-1", "p": 0.118}],
                "grid": [[0.1, 0.1], [0.1, 0.1]], "grid_other": 0.16,
                "full_grid": [[0.1, 0.1], [0.1, 0.1]],
            })),
        )
        conn.execute(
            """INSERT INTO grades
               (fd_match_id, home_goals, away_goals, outcome, logloss_1x2, rps_1x2,
                logloss_over25, logloss_btts, base_logloss_1x2, graded_at)
               VALUES (7101, 2, 1, 'H', 0.73, 0.12, 0.4, 0.5, 0.9, ?)""",
            (kickoff,),
        )

    client = TestClient(webapp.app)
    matches = client.get("/api/matches", params={"date": kickoff[:10]})
    assert matches.status_code == 200
    match = matches.json()["matches"][0]
    assert match["forecast"]["pick"] == "H"
    assert match["result"] == {"home_goals": 2, "away_goals": 1, "outcome": "H"}
    assert match["pick_hit"] is True

    details = client.get("/api/matches/7101")
    assert details.status_code == 200
    d = details.json()
    assert d["competition"]["code"] == "PL"
    assert d["competition"]["name"] == "Premier League"
    assert d["competition"]["stage"] is None
    assert d["home"] == {"name": "Arsenal", "badge_url": None}
    assert d["forecast"]["pick"] == "H"
    assert d["goals"] == {"exp_home": 1.7, "exp_away": 1.1, "exp_total": 2.8,
                          "over": {"0.5": 1.0, "1.5": 1.0, "2.5": 0.55, "3.5": 0.05, "4.5": 0.0},
                          "btts": 0.52}
    assert d["correct_score"]["grid_other"] == 0.16
    assert d["result"] == {"home_goals": 2, "away_goals": 1, "outcome": "H"}
    assert d["validation"]["1x2"] is None
    corners = d["corners"]
    assert corners["available"] is True or corners.get("available") is False

    days = client.get("/api/results/days")
    assert days.status_code == 200
    assert {"date": kickoff[:10], "n": 1, "hits": 1} in days.json()
    results = client.get("/api/results", params={"date": kickoff[:10]})
    assert results.json()["summary"] == {"n": 1, "hits": 1, "accuracy": 1.0}
    insights = client.get("/api/insights", params={"source": "live"})
    assert insights.json()["n"] == 1
    assert insights.json()["comparison"][0]["model"] == "Dixon-Coles"
    assert client.get("/api/insights", params={"source": "backtest"}).json()["available"] is False


def test_current_weekly_slate_api(env, monkeypatch):
    from fastapi.testclient import TestClient
    import app as webapp

    monkeypatch.delenv("APP_PASSWORD", raising=False)
    kickoff = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    season = config.season_label(datetime.now(timezone.utc).date())
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures VALUES
               (7201, 'PL', ?, ?, 'TIMED', 'Home FC', 'Away FC', 'Home', 'Away', ?)""",
            (season, kickoff, kickoff),
        )
        conn.execute(
            """INSERT INTO predictions
               (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                p_over25, p_btts, xg_home, xg_away, markets_json)
               VALUES (7201, ?, ?, 0.6, 0.2, 0.2, 0.5, 0.5, 1.5, 1.0, ?)""",
            (kickoff, kickoff, json.dumps({
                "top_scores": [{"score": "1-1", "p": 0.12}],
                "full_grid": [[0.1, 0.1], [0.1, 0.7]],
            })),
        )

    response = TestClient(webapp.app).get("/api/slates/current")

    assert response.status_code == 200
    slate = response.json()
    assert slate["result_slate"]["n"] == 1
    assert slate["result_slate"]["picks"][0]["home"] == "Home"
    assert slate["result_slate"]["picks"][0]["label"] == "Home win"
    assert slate["correct_score_slate"]["picks"][0]["score"] == "1-1"
    assert slate["correct_score_slate"]["picks"][0]["away"] == "Away"


def test_ai_and_prediction_endpoints(env, monkeypatch):
    from fastapi.testclient import TestClient
    import app as webapp

    monkeypatch.delenv("APP_PASSWORD", raising=False)
    kickoff = (datetime.now(timezone.utc) + timedelta(days=2)).strftime("%Y-%m-%dT15:00:00Z")
    created = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT12:00:00Z")
    season = config.season_label(datetime.now(timezone.utc).date())

    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd, home, away, updated_at)
               VALUES (9101, 'PL', ?, ?, 'TIMED', 'Arsenal FC', 'Liverpool FC', 'Arsenal', 'Liverpool', ?)""",
            (season, kickoff, created),
        )
        conn.execute(
            """INSERT INTO predictions
               (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                p_over15, p_over25, p_btts, xg_home, xg_away, markets_json, model_version)
               VALUES (9101, ?, ?, 0.50, 0.25, 0.25, 0.80, 0.55, 0.50, 1.8, 1.1, ?, 'dc')""",
            (created, created, json.dumps({
                "over": {"1.5": 0.80, "2.5": 0.55, "3.5": 0.25},
                "top_scores": [{"score": "2-1", "p": 0.12}],
                "grid": [[0.05, 0.05], [0.10, 0.15]],
                "grid_other": 0.20,
            })),
        )

    client = TestClient(webapp.app)

    # Predictions endpoint
    pred_res = client.get("/api/predictions/9101")
    assert pred_res.status_code == 200
    pred = pred_res.json()
    assert pred["match_id"] == 9101
    assert pred["competition"] == "PL"
    assert pred["home_team"] == "Arsenal"
    assert pred["away_team"] == "Liverpool"
    assert pred["original_probabilities"] == {"H": 0.5, "D": 0.25, "A": 0.25}
    assert pred["final_probabilities"] == {"H": 0.5, "D": 0.25, "A": 0.25}
    assert pred["pick"] == "H"

    # Markets endpoint
    mkt_res = client.get("/api/markets/9101")
    assert mkt_res.status_code == 200
    mkts = mkt_res.json()["markets"]
    assert mkts["1x2"] == {"H": 0.5, "D": 0.25, "A": 0.25}
    assert mkts["double_chance"]["1X"] == 0.75
    assert mkts["double_chance"]["12"] == 0.75
    assert mkts["double_chance"]["X2"] == 0.5
    assert mkts["goal_totals"]["2.5"] == 0.55
    assert mkts["btts"] == {"yes": 0.50, "no": 0.50}
    assert mkts["player_goalscorer"]["available"] is False

    # AI analyze endpoint (with Fake AI Client)
    class FakeAI:
        @staticmethod
        def analyze_match(payload):
            return {
                "match_id": payload["match_id"],
                "analysis_timestamp": created,
                "evidence_summary": "Arsenal home form solid, Liverpool balanced.",
                "supporting_factors": ["Home form"],
                "challenging_factors": ["Away counter-attack"],
                "draw_observations": "Draw rate 25%",
                "missing_or_uncertain": payload["missing_or_uncertain"],
                "suggested_adjustment": {"H": 0.48, "D": 0.27, "A": 0.25},
                "adjustment_explanation": "Slight upward shift on draw.",
                "analysis_confidence": "medium",
                "source_references": [],
                "recommendation": "retain",
            }

    monkeypatch.setattr(ai_intelligence, "OpenRouterClient", lambda **kwargs: FakeAI())

    analyze_res = client.post("/api/ai/analyze/9101")
    assert analyze_res.status_code == 200
    an_data = analyze_res.json()
    assert an_data["status"] == "completed"
    assert an_data["analysis"]["recommendation"] == "retain"
    assert an_data["decision"]["original_probabilities"] == {"H": 0.5, "D": 0.25, "A": 0.25}

    # AI analysis retrieval
    get_an_res = client.get("/api/ai/analysis/9101")
    assert get_an_res.status_code == 200
    assert get_an_res.json()["analysis"]["recommendation"] == "retain"

    # Match details now includes AI analysis and decision
    detail_res = client.get("/api/matches/9101")
    assert detail_res.status_code == 200
    d = detail_res.json()
    assert d["ai_analysis"] is not None
    assert d["ai_analysis"]["recommendation"] == "retain"
    assert d["decision"]["final_probabilities"] == {"H": 0.5, "D": 0.25, "A": 0.25}

    # Model performance and comparison endpoints
    perf_res = client.get("/api/model/performance")
    assert perf_res.status_code == 200
    comp_res = client.get("/api/model/comparison")
    assert comp_res.status_code == 200
    assert comp_res.json()["champion"] == "Dixon-Coles (dc)"
    assert comp_res.json()["ai_metrics"]["total_analyses"] >= 1


def test_load_history_skips_leagues_without_a_source(env, monkeypatch):
    monkeypatch.setattr(load_history, "LEAGUES", {
        "CL": {"name": "Champions League", "fd_code": "CL", "pb_name": None},
    })

    def unexpected_scraper(*args, **kwargs):
        raise AssertionError("no football-data.co.uk scraper should be created for CL")

    monkeypatch.setattr(load_history.pb.scrapers, "FootballData", unexpected_scraper)
    load_history.load_history(["2025-2026"])


def test_match_context_uses_recent_history(env):
    from app import _add_match_context

    history = [
        ("2025-08-15", "Arsenal", "Chelsea", 2, 1),
        ("2025-09-10", "Chelsea", "Arsenal", 1, 0),
        ("2025-10-01", "Arsenal", "Chelsea", 1, 1),
        ("2025-11-12", "Chelsea", "Arsenal", 0, 2),
    ]
    with db.connect() as conn:
        conn.executemany(
            "INSERT INTO matches (league, season, match_date, home, away, home_goals, away_goals) VALUES ('PL', ?, ?, ?, ?, ?, ?)",
            [(f"2025-{index}", *match) for index, match in enumerate(history)],
        )
        fixtures = [
            {"league": "PL", "home": "Arsenal", "away": "Chelsea"},
            {"league": "PL", "home": "Chelsea", "away": "Arsenal"},
        ]
        _add_match_context(conn, fixtures)

    assert fixtures[0]["home_form"] == ["W", "D", "L", "W"]
    assert fixtures[0]["away_form"] == ["L", "D", "W", "L"]
    assert [match["fixture_outcome"] for match in fixtures[0]["h2h"]] == ["W", "D", "L", "W"]
    assert [match["fixture_outcome"] for match in fixtures[1]["h2h"]] == ["L", "D", "W", "L"]


def test_name_matching(env):
    model_names = set(TEAMS)
    aliases = {"Manchester City FC": "Man City"}
    assert names.resolve("Arsenal FC", "Arsenal", model_names, aliases) == "Arsenal"
    assert names.resolve("Newcastle United FC", "Newcastle", model_names, aliases) == "Newcastle"
    assert names.resolve("Manchester City FC", "Man City", model_names, aliases) == "Man City"
    assert names.resolve("AFC Bournemouth", "Bournemouth", model_names, aliases) == "Bournemouth"
    assert names.resolve("Wolverhampton Wanderers FC", "Wolves", model_names, {}) == "Wolves"  # short name matches
    assert names.resolve("Wolverhampton Wanderers FC", None, model_names, {}) is None  # no short name: needs an alias
    assert names.resolve("Wolverhampton Wanderers FC", None, model_names, {"Wolverhampton Wanderers FC": "Wolves"}) == "Wolves"


def test_full_pipeline(env, monkeypatch):
    today = datetime.now(timezone.utc).date()
    hist = make_history(today)
    store(hist)
    modeling.train_all()
    assert (modeling.MODELS_DIR / "PL.pkl").exists()
    evaluate.run_evaluation()
    # invent two upcoming fixtures among pairs not yet played this season
    cur = hist[hist.season == config.season_label(today)]
    played = set(zip(cur.home, cur.away))
    todo = [(h, a) for h in TEAMS for a in TEAMS if h != a and (h, a) not in played][:2]
    kick = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    with db.connect() as conn:
        for n, (h, a) in enumerate(todo, start=1):
            conn.execute("INSERT INTO fixtures VALUES (?, 'PL', ?, ?, 'TIMED', ?, ?, ?, ?, ?)",
                         (n, config.season_label(today), kick, h, a, h, a, kick))
        conn.executemany(
            "INSERT INTO team_crests VALUES ('PL', ?, ?, ?)",
            [(todo[0][0], "https://example.test/home.png", kick),
             (todo[0][1], "https://example.test/away.png", kick)],
        )
        conn.execute("INSERT INTO fixtures VALUES (99, 'PL', ?, ?, 'TIMED', 'Mystery FC', 'Arsenal', NULL, 'Arsenal', ?)",
                     (config.season_label(today), kick, kick))
    predict.make_predictions()
    with db.connect() as conn:
        preds = conn.execute("SELECT * FROM predictions").fetchall()
        assert len(preds) == 2
        snapshots = conn.execute("SELECT * FROM forecast_snapshots").fetchall()
        assert len(snapshots) == 2
        assert all(row["model_version"] in ("dc", "dc_elo50", "dc_platt") for row in snapshots)
        assert all(row["forecast_id"] for row in snapshots)
        assert all(row["kickoff_utc"] == kick for row in snapshots)
        assert all(row["competition"] == "PL" for row in snapshots)
        for p in preds:
            assert p["p_home"] + p["p_draw"] + p["p_away"] == pytest.approx(1.0, abs=1e-6)
            assert 0 < p["p_over25"] < 1 and 0 < p["p_btts"] < 1
        # results arrive later
        for n, (h, a) in enumerate(todo, start=1):
            conn.execute(
                "INSERT INTO matches (league, season, match_date, home, away, home_goals, away_goals) VALUES ('PL', ?, ?, ?, ?, 2, 1)",
                (config.season_label(today), today.isoformat(), h, a),
            )
    predict.grade_predictions()
    with db.connect() as conn:
        g = conn.execute("SELECT * FROM grades").fetchall()
        assert len(g) == 2 and g[0]["outcome"] == "H"
        assert g[0]["logloss_1x2"] > 0
        first = todo[0]
        conn.execute(
            "UPDATE matches SET home_goals = 0, away_goals = 2 WHERE league = 'PL' AND home = ? AND away = ?",
            first,
        )
    predict.grade_predictions()
    with db.connect() as conn:
        corrected = conn.execute(
            "SELECT g.outcome, COUNT(r.fd_match_id) AS revisions "
            "FROM grades g LEFT JOIN result_revisions r ON r.fd_match_id = g.fd_match_id "
            "JOIN fixtures f ON f.fd_match_id = g.fd_match_id "
            "WHERE f.home = ? AND f.away = ?",
            first,
        ).fetchone()
        assert corrected["outcome"] == "A"
        assert corrected["revisions"] == 1
    # web app
    from fastapi.testclient import TestClient
    import app as webapp
    monkeypatch.delenv("APP_PASSWORD", raising=False)
    client = TestClient(webapp.app)
    r = client.get("/")
    assert r.status_code == 200 and "Track record" in r.text and "Team name not matched yet" in r.text
    assert "Asian handicap" in r.text and "Head-to-head" in r.text
    assert "https://example.test/home.png" in r.text and "https://example.test/away.png" in r.text
    assert 'class="collapsible-panel league-fixtures is-open"' in r.text
    assert 'class="lg-toggle" type="button" aria-expanded="true"' in r.text
    hz = client.get("/healthz").json()
    assert hz["status"] == "ok"
    assert "fixtures" in hz.get("db", {}) and "predictions" in hz.get("db", {})
    assert len(client.get("/api/ledger").json()["recent"]) == 2
    monkeypatch.setenv("APP_PASSWORD", "secret")
    assert client.get("/").status_code == 401
    assert client.get("/", auth=("pitchprob", "wrong")).status_code == 401
    assert client.get("/", auth=("pitchprob", "secret")).status_code == 200


def test_sync_fixtures_parsing(env, monkeypatch):
    store(make_history(datetime.now(timezone.utc).date()))
    monkeypatch.setattr(sync_fixtures, "FOOTBALL_DATA_TOKEN", "x")
    monkeypatch.setattr(sync_fixtures, "LEAGUES", {"PL": config.LEAGUES["PL"]})
    monkeypatch.setattr(sync_fixtures.time, "sleep", lambda s: None)
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).strftime("%Y-%m-%dT15:00:00Z")

    class FakeResp:
        status_code = 200
        def json(self):
            team = lambda i, n, s: {
                "id": i, "name": n, "shortName": s, "tla": "XXX",
                "crest": f"https://example.test/crests/{i}.png",
            }
            return {"teams": [team(1, "Arsenal FC", "Arsenal"), team(2, "Chelsea FC", "Chelsea")],
                    "matches": [
                {"id": 5001, "utcDate": tomorrow, "status": "TIMED", "matchday": 10,
                 "homeTeam": team(1, "Arsenal FC", "Arsenal"), "awayTeam": team(2, "Chelsea FC", "Chelsea"),
                 "score": {"winner": None, "fullTime": {"home": None, "away": None}}},
                {"id": 5002, "utcDate": tomorrow, "status": "FINISHED", "matchday": 10,
                 "homeTeam": team(3, "Everton FC", "Everton"), "awayTeam": team(4, "Fulham FC", "Fulham"),
                 "score": {"winner": "DRAW", "fullTime": {"home": 1, "away": 1}}}]}

    monkeypatch.setattr(sync_fixtures.requests, "get", lambda *a, **k: FakeResp())
    sync_fixtures.sync_fixtures()
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM fixtures").fetchall()
        crests = conn.execute("SELECT team_fd, crest_url FROM team_crests ORDER BY team_fd").fetchall()
    assert len(rows) == 1 and rows[0]["home"] == "Arsenal" and rows[0]["away"] == "Chelsea"
    assert [(row["team_fd"], row["crest_url"]) for row in crests] == [
        ("Arsenal FC", "https://example.test/crests/1.png"),
        ("Chelsea FC", "https://example.test/crests/2.png"),
    ]


def test_load_history_shape(env, monkeypatch):
    df = pd.DataFrame({
        "date": pd.to_datetime(["2025-08-16", "2025-08-17", "2025-08-18"]),
        "team_home": ["Arsenal", "Chelsea", "Everton"], "team_away": ["Fulham", "Leeds", "Wolves"],
        "goals_home": [2.0, 1.0, np.nan], "goals_away": [0.0, 1.0, np.nan]})

    class FakeScraper:
        def __init__(self, comp, season, *a): pass
        def get_fixtures(self): return df

    monkeypatch.setattr(load_history.pb.scrapers, "FootballData", FakeScraper)
    monkeypatch.setattr(load_history, "LEAGUES", {"PL": config.LEAGUES["PL"]})
    load_history.load_history(["2025-2026"])
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM matches").fetchone()[0] == 2  # the unplayed row is dropped


def test_load_history_strict_failure(env, monkeypatch):
    class BrokenScraper:
        def __init__(self, comp, season, *args):
            raise OSError("source unavailable")

    monkeypatch.setattr(load_history.pb.scrapers, "FootballData", BrokenScraper)
    monkeypatch.setattr(load_history, "LEAGUES", {"PL": config.LEAGUES["PL"]})

    with pytest.raises(RuntimeError, match="Could not refresh PL results"):
        load_history.load_history(["2025-2026"], strict=True)


def test_sync_fixtures_strict_failure(env, monkeypatch):
    class FailedResponse:
        status_code = 503
        text = "temporarily unavailable"

    monkeypatch.setattr(sync_fixtures, "FOOTBALL_DATA_TOKEN", "test-token")
    monkeypatch.setattr(sync_fixtures, "LEAGUES", {"PL": config.LEAGUES["PL"]})
    monkeypatch.setattr(sync_fixtures.requests, "get", lambda *args, **kwargs: FailedResponse())
    monkeypatch.setattr(sync_fixtures.time, "sleep", lambda seconds: None)

    with pytest.raises(RuntimeError, match="Could not fetch PL fixtures: HTTP 503"):
        sync_fixtures.sync_fixtures(strict=True)


def test_sync_fixtures_strict_fails_when_no_competitions_are_accessible(env, monkeypatch):
    class ForbiddenResponse:
        status_code = 403
        text = "competition unavailable"

    monkeypatch.setattr(sync_fixtures, "FOOTBALL_DATA_TOKEN", "test-token")
    monkeypatch.setattr(sync_fixtures, "LEAGUES", {"PL": config.LEAGUES["PL"]})
    monkeypatch.setattr(sync_fixtures.requests, "get", lambda *args, **kwargs: ForbiddenResponse())

    with pytest.raises(RuntimeError, match="No football-data.org competitions"):
        sync_fixtures.sync_fixtures(strict=True)


def test_streamlit_dashboard_smoke():
    from streamlit.testing.v1 import AppTest

    script = Path(__file__).resolve().parents[1] / "streamlit_app.py"
    result = AppTest.from_file(str(script), default_timeout=30).run()

    assert not result.exception
    # The matches page renders its title inside the matchday hero markup.
    markdown = "".join(item.value for item in result.markdown)
    assert "Matches</h1>" in markdown or ">Matches</" in markdown
    buttons = [item.label for item in result.button]
    assert any(label.startswith("Show fixtures for ") for label in buttons)
    assert any(label.startswith("Filter matches by All") for label in buttons)
    assert any(label.startswith("Filter matches by Premier League") for label in buttons)
    assert any(label.startswith("Filter matches by Champions League") for label in buttons)
    assert any(label.startswith("Filter matches by UEFA Nations League") for label in buttons)
    assert any(item.label.endswith("Matches") for item in result.button)
    assert any(item.label.endswith("Results") for item in result.button)
    assert any(item.label.endswith("Insights") for item in result.button)
    assert not result.radio and not result.multiselect

    match_buttons = [item for item in result.button if item.key and item.key.startswith("select-match-")]
    assert not any(item.key and item.key.startswith("select-match-arrow-") for item in result.button)
    if match_buttons:
        selected_match = match_buttons[-1]
        selected_id = int(selected_match.key.removeprefix("select-match-"))
        selected_match.click().run()
        assert result.session_state["selected_match_id"] == selected_id
        assert not result.exception
        assert [item.label for item in result.tabs] == [
            "Overview", "Goals", "Correct score", "Corners", "Form & H2H",
            "Team matches", "AI analysis",
        ]

    tomorrow_iso = (datetime.now(timezone.utc).date() + timedelta(days=1)).isoformat()
    tomorrow = next(
        item for item in result.button if item.label == f"Show fixtures for {tomorrow_iso}"
    )
    tomorrow.click().run()
    assert result.session_state["match_date"] == datetime.now(timezone.utc).date() + timedelta(days=1)
    assert not result.exception
    results_button = next(item for item in result.button if item.label.endswith("Results"))
    results_button.click().run()
    assert result.session_state["page"] == "Results"
    assert not result.exception


def test_check_access_and_status(env, monkeypatch, capsys):
    monkeypatch.setattr(sync_fixtures, "FOOTBALL_DATA_TOKEN", "x")

    class FakeResp:
        status_code = 200
        def json(self):
            return {"competitions": [{"code": c, "name": c} for c in ("PL", "PD", "SA", "BL1", "CL")]}

    monkeypatch.setattr(sync_fixtures.requests, "get", lambda *a, **k: FakeResp())
    sync_fixtures.check_access()
    out = capsys.readouterr().out
    assert "OK      PL" in out and "MISSING FL1" in out
    import cli
    store(make_history(datetime.now(timezone.utc).date()))
    cli.status()
    out = capsys.readouterr().out
    assert "PL" in out
    assert "AI analyses:" in out
    cli._run_ai_status()
    ai_out = capsys.readouterr().out
    assert "OpenRouter API Usage:" in ai_out


def test_lock_before_kickoff(env, monkeypatch):
    """A fixture inside the lock window must not be written by make_predictions."""
    today = datetime.now(timezone.utc).date()
    store(make_history(today))
    modeling.train_all()
    kick_future = (datetime.now(timezone.utc) + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
    kick_locked = (datetime.now(timezone.utc) + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")
    season = config.season_label(today)
    with db.connect() as conn:
        conn.execute("INSERT INTO fixtures VALUES (1, 'PL', ?, ?, 'TIMED', 'Man City', 'Arsenal', 'Man City', 'Arsenal', ?)",
                     (season, kick_future, kick_future))
        conn.execute("INSERT INTO fixtures VALUES (2, 'PL', ?, ?, 'TIMED', 'Chelsea', 'Liverpool', 'Chelsea', 'Liverpool', ?)",
                     (season, kick_locked, kick_locked))
    predict.make_predictions()
    with db.connect() as conn:
        preds = conn.execute("SELECT fd_match_id FROM predictions").fetchall()
        ids = {p["fd_match_id"] for p in preds}
    assert 1 in ids, "fixture outside lock window should be predicted"
    assert 2 not in ids, "fixture inside lock window must not be predicted"


def test_teams_command(env, capsys):
    import cli
    store(make_history(datetime.now(timezone.utc).date()))
    cli.teams("PL")
    assert "Man City" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        cli.teams(None)


def _insert_snapshot_match(
    match_id: int,
    kickoff: str = "2026-12-30T15:00:00Z",
    created: str = "2026-12-20T12:00:00Z",
):
    """Fixture + prediction + base (pre-AI) forecast snapshot, predict-style."""
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd,
                home, away, updated_at)
               VALUES (?, 'PL', '2026-2027', ?, 'TIMED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)""",
            (match_id, kickoff, created),
        )
        conn.execute(
            """INSERT INTO predictions
               (fd_match_id, created_at, model_trained_at, p_home, p_draw, p_away,
                p_over15, p_over25, p_btts, xg_home, xg_away, model_version)
               VALUES (?, ?, ?, 0.50, 0.25, 0.25, 0.80, 0.55, 0.50, 1.8, 1.1, 'dc')""",
            (match_id, created, created),
        )
        conn.execute(
            """INSERT INTO forecast_snapshots
               (fd_match_id, created_at, forecast_id, kickoff_utc, competition,
                home_team, away_team, feature_version, predicted_score, confidence,
                model_trained_at, model_version, p_home, p_draw, p_away,
                p_over15, p_over25, p_btts, xg_home, xg_away,
                markets_json, corners_json, original_probabilities_json,
                ai_probabilities_json, final_probabilities_json, ai_analysis_id, no_pick)
               VALUES (?, ?, ?, ?, 'PL', 'Arsenal', 'Chelsea', 'dc-v1', '"2-1"', 'HIGH',
                       ?, 'dc', 0.50, 0.25, 0.25, 0.80, 0.55, 0.50, 1.8, 1.1,
                       NULL, NULL, ?, NULL, NULL, NULL, 0)""",
            (match_id, created, f"base-{match_id}", kickoff, created,
             json.dumps({"H": 0.5, "D": 0.25, "A": 0.25}, separators=(",", ":"))),
        )


def _retain_analysis(payload):
    return {
        "match_id": payload["match_id"],
        "analysis_timestamp": "2026-12-29T12:00:00Z",
        "evidence_summary": "Limited pre-cutoff evidence only.",
        "supporting_factors": ["Home form"],
        "challenging_factors": [],
        "draw_observations": "No verified draw evidence.",
        "missing_or_uncertain": payload["missing_or_uncertain"],
        "suggested_adjustment": None,
        "adjustment_explanation": "No verified evidence supports an adjustment.",
        "analysis_confidence": "low",
        "source_references": [],
        "recommendation": "retain",
    }


def test_ai_decision_persists_immutable_snapshot_version(env):
    import ai_pipeline

    _insert_snapshot_match(8301)
    monkey_analysis = type("FakeAI", (), {"analyze_match": staticmethod(_retain_analysis)})()

    first = ai_pipeline.record_decision(8301, client=monkey_analysis)
    assert first["analysis_reused"] is False
    assert first["snapshot_forecast_id"] is not None
    assert first["decision"]["no_pick"] is True  # injury/lineup evidence unavailable

    with db.connect() as conn:
        rows = conn.execute(
            """SELECT forecast_id, ai_analysis_id, no_pick, ai_probabilities_json,
                      final_probabilities_json, original_probabilities_json,
                      kickoff_utc, home_team, model_version
               FROM forecast_snapshots WHERE fd_match_id = 8301
               ORDER BY created_at"""
        ).fetchall()
    assert len(rows) == 2
    base, versioned = rows
    # Base snapshot untouched.
    assert base["forecast_id"] == "base-8301"
    assert base["ai_analysis_id"] is None and base["no_pick"] == 0
    # New version carries the decision, never mutated afterwards.
    assert versioned["forecast_id"] == first["snapshot_forecast_id"]
    assert versioned["ai_analysis_id"] == first["analysis_id"]
    assert versioned["no_pick"] == 1
    assert versioned["ai_probabilities_json"] is None  # recommendation was retain
    assert json.loads(versioned["final_probabilities_json"]) == {"H": 0.5, "D": 0.25, "A": 0.25}
    assert versioned["kickoff_utc"] == "2026-12-30T15:00:00Z"
    assert versioned["home_team"] == "Arsenal"

    # Idempotent: re-recording reuses the analysis and creates no new version.
    second = ai_pipeline.record_decision(8301, client=monkey_analysis)
    assert second["analysis_reused"] is True
    assert second["snapshot_forecast_id"] == first["snapshot_forecast_id"]
    with db.connect() as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM forecast_snapshots WHERE fd_match_id = 8301"
        ).fetchone()[0] == 2


def _kickoff_in_hours(hours: float) -> str:
    """Kickoff timestamp relative to now, inside the AI batch kickoff window."""
    dt = datetime.now(timezone.utc) + timedelta(hours=hours)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def test_ai_batch_skips_cached_and_stops_on_usage_limit(env, monkeypatch):
    import ai_client
    import ai_pipeline

    for mid, hours in ((8302, 14), (8303, 20), (8304, 26)):
        _insert_snapshot_match(mid, kickoff=_kickoff_in_hours(hours))

    class LimitedAI:
        calls = 0

        @classmethod
        def analyze_match(cls, payload):
            cls.calls += 1
            if cls.calls >= 2:
                raise ai_client.AIUsageLimitError("Daily AI request limit reached (22).")
            return _retain_analysis(payload)

    summary = ai_pipeline.run_batch(client=LimitedAI)
    assert summary["analyzed"] == [8302]
    assert summary["failed"] == []
    assert summary["stopped"] is not None and "limit" in summary["stopped"].lower()

    # Second pass: the cached match must not be billed again; the others hit
    # the usage limit and stop the batch.
    class LimitAI:
        billed = []

        @classmethod
        def analyze_match(cls, payload):
            cls.billed.append(int(payload["match_id"]))
            raise ai_client.AIUsageLimitError("Daily AI request limit reached (22).")

    second = ai_pipeline.run_batch(client=LimitAI)
    assert second["skipped_cached"] == [8302]
    assert second["analyzed"] == []
    assert LimitAI.billed == [8303]  # 8302 never re-billed; batch halts at first limit error
    assert second["stopped"] is not None and "limit" in second["stopped"].lower()


def test_ai_batch_continues_after_per_match_request_error(env):
    import ai_client
    import ai_pipeline

    for mid, hours in ((8312, 14), (8313, 20)):
        _insert_snapshot_match(mid, kickoff=_kickoff_in_hours(hours))

    class FlakyAI:
        @staticmethod
        def analyze_match(payload):
            if int(payload["match_id"]) == 8312:
                raise ai_client.AIRequestError("upstream timeout")
            return _retain_analysis(payload)

    summary = ai_pipeline.run_batch(client=FlakyAI)
    assert [f["match_id"] for f in summary["failed"]] == [8312]
    assert summary["analyzed"] == [8313]
    assert summary["stopped"] is None


def test_ai_batch_ignores_fixtures_outside_kickoff_window(env, monkeypatch):
    import ai_pipeline

    _insert_snapshot_match(8322, kickoff=_kickoff_in_hours(20))       # inside window
    _insert_snapshot_match(8323, kickoff=_kickoff_in_hours(24 * 6))   # 6 days out

    class RecordingAI:
        billed = []

        @classmethod
        def analyze_match(cls, payload):
            cls.billed.append(int(payload["match_id"]))
            return _retain_analysis(payload)

    summary = ai_pipeline.run_batch(client=RecordingAI)
    assert summary["analyzed"] == [8322]
    assert RecordingAI.billed == [8322]

    # Widening the window to 7 days makes the far fixture eligible again.
    import config
    monkeypatch.setattr(config, "AI_BATCH_KICKOFF_WINDOW_HOURS", 7 * 24)
    summary = ai_pipeline.run_batch(client=RecordingAI)
    assert summary["skipped_cached"] == [8322]  # 8322 re-gated from cache, not re-billed
    assert summary["analyzed"] == [8323]
    assert sorted(RecordingAI.billed) == [8322, 8323]


def test_cli_ai_analyze_persists_decision(env, capsys, monkeypatch):
    import ai_intelligence
    import cli

    _insert_snapshot_match(8321)
    monkeypatch.setattr(ai_intelligence, "OpenRouterClient", lambda **kwargs: type(
        "FakeAI", (), {"analyze_match": staticmethod(_retain_analysis)})())

    cli._run_ai_analyze(8321)
    out = capsys.readouterr().out
    assert "NO PICK:                True" in out
    assert "Snapshot forecast ID: " in out and "(none" not in out.split("Snapshot forecast ID:")[1][:40]

    with db.connect() as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM forecast_snapshots WHERE ai_analysis_id IS NOT NULL"
        ).fetchone()[0] == 1


def _scheduler_fake_runners(calls):
    return {
        "daily_pipeline": lambda: (calls.append("daily_pipeline") or (True, "ok")),
        "lineup_refresh": lambda: (calls.append("lineup_refresh") or (True, "ok")),
        "ai_batch": lambda: (calls.append("ai_batch") or (True, "ok")),
        "monitoring": lambda: (calls.append("monitoring") or (True, "ok")),
    }


def test_scheduler_runs_due_jobs_once_and_retries_failures(env):
    import scheduler

    runners = _scheduler_fake_runners([])
    intervals = {"daily_pipeline": 1440, "lineup_refresh": 720, "ai_batch": 60, "monitoring": 10080}
    t0 = datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc)

    # First tick: everything is due.
    results = scheduler.tick(now=t0, runners=runners, intervals=intervals)
    assert sorted(r["job"] for r in results if r["status"] == "ok") == [
        "ai_batch", "daily_pipeline", "lineup_refresh", "monitoring",
    ]

    # Second tick 10 minutes later: nothing is due.
    calls = []
    runners2 = _scheduler_fake_runners(calls)
    results = scheduler.tick(now=t0 + timedelta(minutes=10), runners=runners2, intervals=intervals)
    assert calls == []
    assert all(r["status"] == "skipped" for r in results)

    # One hour later: only ai_batch is due again.
    calls = []
    runners3 = _scheduler_fake_runners(calls)
    scheduler.tick(now=t0 + timedelta(hours=1), runners=runners3, intervals=intervals)
    assert calls == ["ai_batch"]

    # A failing job records the error and reruns on the next tick.
    def failing():
        raise RuntimeError("boom")

    runners4 = {"ai_batch": failing}
    results = scheduler.tick(now=t0 + timedelta(hours=2), runners=runners4, intervals=intervals)
    assert results[0]["status"] == "error" and "boom" in results[0]["detail"]
    results = scheduler.tick(now=t0 + timedelta(hours=3), runners=runners4, intervals=intervals)
    assert results[0]["status"] == "error"  # retried, not skipped


def test_scheduler_lock_blocks_duplicates_and_breaks_stale_locks(env):
    import scheduler

    assert scheduler.acquire_lock() is True
    assert scheduler.acquire_lock() is False  # live lock refuses
    scheduler.release_lock()
    assert scheduler.acquire_lock() is True   # free again

    # Stale lock (older than max age) is broken automatically.
    scheduler.release_lock()
    lock = scheduler._lock_path()
    lock.write_text('{"pid": 1, "acquired_at": "2020-01-01T00:00:00+00:00"}')
    old = time.time() - (scheduler.LOCK_MAX_AGE_HOURS * 3600 + 60)
    os.utime(lock, (old, old))
    assert scheduler.acquire_lock() is True
    scheduler.release_lock()


def _sm_between_payload(home: str, away: str, start: datetime, sm_id: int):
    return {
        "data": [
            {
                "id": sm_id,
                "league_id": 501,
                "name": f"{home} vs {away}",
                "starting_at": start.strftime("%Y-%m-%d %H:%M:%S"),
                "starting_at_timestamp": int(start.timestamp()),
                "participants": [{"id": 1, "name": home}, {"id": 2, "name": away}],
                "sidelined": [],
                "lineups": [],
            }
        ]
    }


def test_lineup_refresh_resolves_and_caches_per_match(env, monkeypatch):
    import scheduler
    import sportmonks

    kickoff = datetime(2026, 12, 24, 20, 0, tzinfo=timezone.utc)
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd,
                home, away, updated_at)
               VALUES (8401, 'PL', '2026-2027', ?, 'SCHEDULED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)""",
            (kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"), kickoff.isoformat()),
        )

    payload = _sm_between_payload("Arsenal", "Chelsea", kickoff, sm_id=19146701)
    matched = scheduler.resolve_schedule_matches(payload, [
        {"fd_match_id": 8401, "home": "Arsenal", "away": "Chelsea", "kickoff_dt": kickoff},
    ])
    assert [(m[0], m[1]["id"]) for m in matched] == [(8401, 19146701)]

    # Cache it and confirm build_match_context's LIKE lookup finds it.
    expires = datetime.combine(kickoff.date() + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)
    assert sportmonks.cache_fixture_for_match(matched[0][1], 8401, expires) is True
    with db.connect() as conn:
        row = conn.execute(
            "SELECT cache_key FROM provider_cache WHERE provider = 'sportmonks' AND cache_key LIKE '%8401%'"
        ).fetchone()
    assert row is not None
    payload_key = json.loads(row["cache_key"])
    assert payload_key["fd_match_id"] == 8401

    # Unresolvable team names are skipped, never guessed.
    other = scheduler.resolve_schedule_matches(payload, [
        {"fd_match_id": 8402, "home": "Everton", "away": "Leeds", "kickoff_dt": kickoff},
    ])
    assert other == []


def test_espn_names_match_and_alias_resolver(env):
    import espn
    import scheduler

    # Exact, alias, and containment matches; non-matches stay non-matches.
    assert espn.names_match("Arsenal", "Arsenal") is True
    assert espn.names_match("Man City", "Manchester City") is True
    assert espn.names_match("Tottenham", "Tottenham Hotspur") is True
    assert espn.names_match("Hull", "Hull City") is True
    assert espn.names_match("Brighton", "Brighton & Hove Albion") is True
    assert espn.names_match("Nott'm Forest", "Nottingham Forest") is True
    assert espn.names_match("Wolves", "Wolverhampton Wanderers") is True
    assert espn.names_match("Everton", "Liverpool") is False
    assert espn.names_match("Leeds", "Manchester United") is False

    # The resolver accepts the comparator and still requires kickoff agreement.
    kickoff = datetime.now(timezone.utc) + timedelta(hours=20)
    payload = {"data": [
        {"id": "evt1", "name": "Hull City vs Leeds United",
         "starting_at_timestamp": int(kickoff.timestamp())},
    ]}
    matched = scheduler.resolve_schedule_matches(payload, [
        {"fd_match_id": 8601, "home": "Hull", "away": "Leeds",
         "kickoff_dt": kickoff + timedelta(minutes=30)},
    ], team_names_match=espn.names_match)
    assert [(m[0], m[1]["id"]) for m in matched] == [(8601, "evt1")]

    # Without the comparator, the same payload stays unresolved (old behavior).
    strict = scheduler.resolve_schedule_matches(payload, [
        {"fd_match_id": 8601, "home": "Hull", "away": "Leeds", "kickoff_dt": kickoff},
    ])
    assert strict == []


def test_scheduler_lineup_refresh_job_end_to_end(env, monkeypatch):
    import config
    import scheduler
    import sportmonks

    monkeypatch.setattr(config, "EVIDENCE_PROVIDER", "sportmonks")
    now = datetime.now(timezone.utc)
    kickoff = now + timedelta(days=3)
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd,
                home, away, updated_at)
               VALUES (8411, 'PL', '2026-2027', ?, 'SCHEDULED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)""",
            (kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"), kickoff.isoformat()),
        )

    class FakeSportMonksClient:
        def __init__(self, *args, **kwargs):
            pass

        def get_fixtures_between(self, start_date, end_date, **kwargs):
            return _sm_between_payload("Arsenal", "Chelsea", kickoff, sm_id=19146701)

    monkeypatch.setattr(config, "SPORTMONKS_API_KEY", "fake-key")
    monkeypatch.setattr(sportmonks, "SportMonksClient", FakeSportMonksClient)
    # Freeze _utcnow to the same clock the fixture was written against, so the
    # fixture falls inside the refresh window on any run date.
    monkeypatch.setattr(scheduler, "_utcnow", lambda: now)

    ok, detail = scheduler.run_lineup_refresh()
    assert ok is True
    assert "1/1" in detail

    with db.connect() as conn:
        row = conn.execute(
            "SELECT payload_json FROM provider_cache WHERE provider = 'sportmonks' AND cache_key LIKE '%8411%'"
        ).fetchone()
    assert row is not None
    normalized = sportmonks.normalize_fixture(json.loads(row["payload_json"]))
    assert normalized["fixture_id"] == 19146701


def test_scheduler_lineup_refresh_espn_end_to_end(env, monkeypatch):
    import config
    import espn
    import scheduler

    monkeypatch.setattr(config, "EVIDENCE_PROVIDER", "espn")
    now = datetime.now(timezone.utc)
    kickoff = now + timedelta(days=3)
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd,
                home, away, updated_at)
               VALUES (8412, 'PL', '2026-2027', ?, 'SCHEDULED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)""",
            (kickoff.strftime("%Y-%m-%dT%H:%M:%SZ"), kickoff.isoformat()),
        )

    class FakeESPNClient:
        def __init__(self, *args, **kwargs):
            pass

        def check_ready(self):
            pass

        def get_fixtures_between(self, start_date, end_date, *, league_codes=None):
            assert "PL" in league_codes
            event = dict(_espn_scoreboard_payload()["events"][0])
            event["date"] = kickoff.strftime("%Y-%m-%dT%H:%MZ")
            event["competitions"] = [dict(event["competitions"][0], date=event["date"])]
            # Shape through the real converter so the fake mimics production.
            return {"data": [espn._event_to_item(event, "PL")]}

        def get_event_summary(self, league_code, event_id):
            return {"rosters": [
                {"homeAway": "home", "team": {"id": "1", "displayName": "Arsenal"},
                 "roster": [{"starter": True,
                             "athlete": {"id": "10", "displayName": "Player One"},
                             "position": {"displayName": "Forward"}}]},
            ]}

        def get_league_injuries(self, league_code):
            return {"injuries": [
                {"team": {"id": "2", "displayName": "Chelsea"},
                 "injuries": [{"athlete": {"id": "20", "displayName": "Player Two"},
                               "status": "Out"}]},
            ]}

        def get_team_record(self, league_code, team_id):
            return {"gamesPlayed": 17.0, "points": 38.0,
                    "homeGamesPlayed": 8.0, "homeWins": 7.0}

        def get_league_standings(self, league_code):
            return {"arsenal": {"rank": 1.0, "points": 38.0, "ppg": 2.24},
                    "chelsea": {"rank": 4.0, "points": 26.0, "ppg": 1.53}}

    monkeypatch.setattr(espn, "ESPNClient", FakeESPNClient)
    monkeypatch.setattr(scheduler, "_utcnow", lambda: now)

    ok, detail = scheduler.run_lineup_refresh()
    assert ok is True
    assert "1/1" in detail and "ESPN" in detail

    with db.connect() as conn:
        row = conn.execute(
            "SELECT payload_json FROM provider_cache WHERE provider = 'espn' AND cache_key LIKE '%8412%'"
        ).fetchone()
    assert row is not None
    normalized = espn.normalize_fixture(json.loads(row["payload_json"]))
    assert normalized["fixture_id"] == "401879185"
    assert normalized["unavailable"][0]["player_name"] == "Player Two"
    assert normalized["lineups"][0]["player_name"] == "Player One"


def test_build_match_context_reads_espn_provider_cache(env, monkeypatch):
    import config
    import espn

    monkeypatch.setattr(config, "EVIDENCE_PROVIDER", "espn")
    _insert_snapshot_match(8413, created="2026-12-20T12:00:00Z",
                           kickoff="2026-12-30T15:00:00Z")
    item = {
        "id": "401879199",
        "league": "PL",
        "name": "Arsenal vs Chelsea",
        "starting_at": "2026-12-30T15:00:00+00:00",
        "starting_at_timestamp": 1798734000,
        "participants": [
            {"id": "1", "name": "Arsenal", "short_name": "Arsenal"},
            {"id": "2", "name": "Chelsea", "short_name": "Chelsea"},
        ],
        "lineups": [
            {"participant_id": "1", "player_id": "10", "player_name": "Player One",
             "position": "Forward", "type": "starter"},
        ],
        "sidelined": [
            {"participant_id": "2", "player_id": "20", "player_name": "Player Two",
             "status": "Out", "category": None, "start_date": None, "end_date": None},
        ],
        "team_form": {"home": "WWDWL", "away": "LDWWL"},
        "last_five": {"home": [{"result": "W", "score": "2-0", "venue": "home",
                                "opponent": "Tottenham Hotspur", "date": "2026-12-06T16:30Z"}]},
        "h2h_series": {"summary": "ARS leads series 4-1", "last_n": "Last 5 Matchups"},
        "odds": {"provider": "DraftKings", "over_under": 3.5,
                 "moneyline": {"home": -525, "draw": 600, "away": 1100},
                 "implied_probabilities": {"H": 0.7878, "D": 0.1339, "A": 0.0782}},
        "records": {"home": {"gamesPlayed": 17.0, "points": 38.0,
                             "homeGamesPlayed": 8.0, "homeWins": 7.0},
                    "away": {"gamesPlayed": 17.0, "points": 26.0}},
        "standings": {"home": {"rank": 1.0, "points": 38.0, "ppg": 2.24},
                      "away": {"rank": 4.0, "points": 26.0, "ppg": 1.53}},
        "lineups_available": True,
        "injuries_available": True,
    }
    expires = datetime.now(timezone.utc) + timedelta(days=2)
    assert espn.cache_fixture_for_match(item, 8413, expires) is True

    context = ai_intelligence.build_match_context(8413)
    assert context["modules"]["injury"]["status"] == "available"
    assert context["modules"]["injury"]["unavailable_players"][0]["player_name"] == "Player Two"
    assert context["modules"]["lineup"]["status"] == "available"
    assert "ESPN" in context["modules"]["lineup"]["source"]
    # Signals beyond the local model are surfaced as advisory modules.
    assert context["modules"]["home_advantage"]["status"] == "available"
    assert context["modules"]["home_advantage"]["splits"]["home"]["homeWins"] == 7.0
    assert context["modules"]["standings"]["status"] == "available"
    assert context["modules"]["standings"]["table_rows"]["home"]["rank"] == 1.0
    assert context["modules"]["market"]["status"] == "available"
    assert "decision engine never weights them directly" in context["modules"]["market"]["note"]


def _insert_ai_graded(
    match_id: int,
    *,
    created: str,
    kickoff: str = "2026-12-30T15:00:00Z",
    original: dict[str, float],
    final: dict[str, float],
    home_goals: int,
    away_goals: int,
):
    """An AI-assisted snapshot version plus its grade — one paired observation."""
    probs = lambda p: json.dumps(p, separators=(",", ":"))
    with db.connect() as conn:
        conn.execute(
            """INSERT INTO fixtures
               (fd_match_id, league, season, kickoff_utc, status, home_fd, away_fd,
                home, away, updated_at)
               VALUES (?, 'PL', '2026-2027', ?, 'FINISHED', 'Arsenal FC', 'Chelsea FC',
                       'Arsenal', 'Chelsea', ?)
               ON CONFLICT(fd_match_id) DO UPDATE SET status = excluded.status""",
            (match_id, kickoff, created),
        )
        conn.execute(
            """INSERT INTO forecast_snapshots
               (fd_match_id, created_at, forecast_id, kickoff_utc, competition,
                home_team, away_team, model_trained_at, model_version,
                p_home, p_draw, p_away, p_over25, p_btts, xg_home, xg_away,
                original_probabilities_json, ai_probabilities_json,
                final_probabilities_json, ai_analysis_id, no_pick)
               VALUES (?, ?, ?, ?, 'PL', 'Arsenal', 'Chelsea', ?, 'dc',
                       ?, ?, ?, 0.55, 0.5, 1.7, 1.1, ?, ?, ?, 'an-8400', 0)
               ON CONFLICT(fd_match_id, created_at) DO NOTHING""",
            (match_id, created, f"ai-{match_id}", kickoff, created,
             original["H"], original["D"], original["A"],
             probs(original), probs(final), probs(final)),
        )
        conn.execute(
            """INSERT INTO grades
               (fd_match_id, home_goals, away_goals, outcome, logloss_1x2, rps_1x2,
                logloss_over25, logloss_btts, base_logloss_1x2, graded_at)
               VALUES (?, ?, ?, ?, 0.5, 0.3, 0.5, 0.5, 1.1, ?)
               ON CONFLICT(fd_match_id) DO NOTHING""",
            (match_id, home_goals, away_goals,
             "H" if home_goals > away_goals else ("D" if home_goals == away_goals else "A"),
             created),
        )


def _probs(h, d, a):
    return {"H": h, "D": d, "A": a}


def test_challenger_compare_verdicts(env):
    import challenger

    # No data yet.
    empty = challenger.compare_records()
    assert empty["n"] == 0 and empty["verdict"] == "insufficient_data"

    # Small sample: AI clearly better, but n < 500 -> insufficient_data.
    for i in range(20):
        _insert_ai_graded(
            8500 + i, created=f"2026-12-2{i // 10}T0{i % 10}:00:00Z",
            original=_probs(0.4, 0.3, 0.3), final=_probs(0.7, 0.2, 0.1),
            home_goals=2, away_goals=0,
        )
    small = challenger.compare_records()
    assert small["n"] == 20
    assert small["delta"] < 0  # AI strictly better on these
    assert small["verdict"] == "insufficient_data"

    # 500 observations where AI improves every prediction -> candidate_promotion.
    # Two prob variants keep the paired deltas from having zero variance.
    with db.connect() as conn:
        conn.execute("DELETE FROM forecast_snapshots WHERE fd_match_id BETWEEN 8500 AND 9099")
        conn.execute("DELETE FROM grades WHERE fd_match_id BETWEEN 8500 AND 9099")
        conn.execute("DELETE FROM fixtures WHERE fd_match_id BETWEEN 8500 AND 9099")
    for i in range(500):
        better = i % 2 == 0
        _insert_ai_graded(
            8600 + i, created="2026-12-20T12:00:00Z",
            original=_probs(0.4, 0.3, 0.3) if better else _probs(0.42, 0.28, 0.3),
            final=_probs(0.7, 0.2, 0.1) if better else _probs(0.66, 0.22, 0.12),
            home_goals=2, away_goals=0,
        )
    better = challenger.compare_records()
    assert better["n"] == 500
    assert better["delta"] < -challenger.MIN_GAIN
    assert better["t_stat"] > challenger.MIN_T_STAT
    assert better["verdict"] == "candidate_promotion"
    assert any(e["competition"] == "PL" for e in better["by_competition"])

    challenger.record_evaluation(better)
    with db.connect() as conn:
        row = conn.execute(
            "SELECT verdict, n FROM challenger_evaluations ORDER BY id DESC LIMIT 1"
        ).fetchone()
    assert row["verdict"] == "candidate_promotion" and row["n"] == 500

    # Wipe and rebuild: AI worse everywhere -> no_gain, even with enough n.
    with db.connect() as conn:
        conn.execute("DELETE FROM forecast_snapshots WHERE fd_match_id BETWEEN 8500 AND 9099")
        conn.execute("DELETE FROM grades WHERE fd_match_id BETWEEN 8500 AND 9099")
        conn.execute("DELETE FROM fixtures WHERE fd_match_id BETWEEN 8500 AND 9099")
    for i in range(500):
        worse = i % 2 == 0
        _insert_ai_graded(
            8600 + i, created="2026-12-20T12:00:00Z",
            original=_probs(0.7, 0.2, 0.1) if worse else _probs(0.66, 0.22, 0.12),
            final=_probs(0.4, 0.3, 0.3) if worse else _probs(0.42, 0.28, 0.3),
            home_goals=2, away_goals=0,
        )
    worse = challenger.compare_records()
    assert worse["verdict"] == "no_gain"
    assert worse["delta"] > 0

    # Scheduler job wiring: returns ok with the comparison detail.
    with db.connect() as conn:
        conn.execute("DELETE FROM challenger_evaluations")
    ok, detail = challenger.run_challenger_evaluation(record=True)
    assert ok is True and "no_gain" in detail
    with db.connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM challenger_evaluations").fetchone()[0] == 1


def test_scheduler_includes_challenger_job(env):
    import scheduler

    assert "challenger_evaluation" in scheduler.JOB_RUNNERS
    calls: list[str] = []
    runners = dict(scheduler.JOB_RUNNERS)
    runners["challenger_evaluation"] = lambda: (calls.append("x") or (True, "ok"))
    runners = {k: (lambda: (True, "ok")) if k != "challenger_evaluation" else runners["challenger_evaluation"]
               for k in scheduler.JOB_RUNNERS}
    results = scheduler.tick(now=datetime(2026, 12, 21, 9, 0, tzinfo=timezone.utc), runners=runners)
    statuses = {r["job"]: r["status"] for r in results}
    assert statuses["challenger_evaluation"] == "ok"


def test_ai_analyze_endpoint_is_rate_limited(env, monkeypatch):
    from fastapi.testclient import TestClient
    import ai_intelligence
    import app as webapp

    monkeypatch.delenv("APP_PASSWORD", raising=False)
    _insert_snapshot_match(8701)
    monkeypatch.setattr(ai_intelligence, "OpenRouterClient", lambda **kwargs: type(
        "FakeAI", (), {"analyze_match": staticmethod(_retain_analysis)})())
    webapp._ai_rate_buckets.clear()

    client = TestClient(webapp.app)
    statuses = [
        client.post("/api/ai/analyze/8701").status_code
        for _ in range(webapp.AI_ANALYZE_RATE_LIMIT + 1)
    ]
    assert all(code == 200 for code in statuses[:-1])
    assert statuses[-1] == 429

