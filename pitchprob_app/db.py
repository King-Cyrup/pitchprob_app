"""SQLite database (a single file, built into Python - nothing to install)."""

import sqlite3
from config import DATA_DIR, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS matches (          -- finished matches, used to train the model
    league TEXT NOT NULL, season TEXT NOT NULL, match_date TEXT NOT NULL,
    home TEXT NOT NULL, away TEXT NOT NULL,
    home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL,
    home_corners INTEGER, away_corners INTEGER,
    PRIMARY KEY (league, season, home, away)
);
CREATE TABLE IF NOT EXISTS intl_matches (
    date TEXT NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    home_score INTEGER NOT NULL,
    away_score INTEGER NOT NULL,
    tournament TEXT NOT NULL,
    neutral INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (date, home_team, away_team)
);
CREATE TABLE IF NOT EXISTS fixtures (         -- upcoming (and recent) matches from football-data.org
    fd_match_id INTEGER PRIMARY KEY, league TEXT NOT NULL, season TEXT NOT NULL,
    kickoff_utc TEXT NOT NULL, status TEXT NOT NULL,
    home_fd TEXT NOT NULL, away_fd TEXT NOT NULL,   -- names as football-data.org writes them
    home TEXT, away TEXT,                           -- names as our model knows them (NULL = not matched yet)
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS fixture_metadata (
    fd_match_id INTEGER PRIMARY KEY REFERENCES fixtures(fd_match_id),
    stage TEXT,
    neutral INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS team_crests (
    league TEXT NOT NULL, team_fd TEXT NOT NULL, crest_url TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (league, team_fd)
);
CREATE TABLE IF NOT EXISTS predictions (
    fd_match_id INTEGER PRIMARY KEY REFERENCES fixtures(fd_match_id),
    created_at TEXT NOT NULL, model_trained_at TEXT NOT NULL,
    p_home REAL NOT NULL, p_draw REAL NOT NULL, p_away REAL NOT NULL,
    p_over25 REAL NOT NULL, p_btts REAL NOT NULL,
    xg_home REAL NOT NULL, xg_away REAL NOT NULL,
    p_over15 REAL,
    markets_json TEXT,
    corners_json TEXT,
    model_version TEXT
);
CREATE TABLE IF NOT EXISTS forecast_snapshots (
    fd_match_id INTEGER NOT NULL REFERENCES fixtures(fd_match_id),
    created_at TEXT NOT NULL,
    forecast_id TEXT,
    kickoff_utc TEXT,
    competition TEXT,
    home_team TEXT,
    away_team TEXT,
    feature_version TEXT,
    predicted_score TEXT,
    confidence TEXT,
    model_trained_at TEXT NOT NULL,
    model_version TEXT NOT NULL,
    p_home REAL NOT NULL,
    p_draw REAL NOT NULL,
    p_away REAL NOT NULL,
    p_over15 REAL,
    p_over25 REAL NOT NULL,
    p_btts REAL NOT NULL,
    xg_home REAL NOT NULL,
    xg_away REAL NOT NULL,
    markets_json TEXT,
    corners_json TEXT,
    original_probabilities_json TEXT,
    ai_probabilities_json TEXT,
    final_probabilities_json TEXT,
    ai_analysis_id TEXT,
    no_pick INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (fd_match_id, created_at)
);
CREATE TABLE IF NOT EXISTS grades (
    fd_match_id INTEGER PRIMARY KEY REFERENCES fixtures(fd_match_id),
    home_goals INTEGER NOT NULL, away_goals INTEGER NOT NULL, outcome TEXT NOT NULL,
    logloss_1x2 REAL NOT NULL, rps_1x2 REAL NOT NULL,
    logloss_over25 REAL NOT NULL, logloss_btts REAL NOT NULL,
    base_logloss_1x2 REAL NOT NULL, graded_at TEXT NOT NULL,
    brier_1x2 REAL,
    logloss_over15 REAL,
    model_version TEXT
);
CREATE TABLE IF NOT EXISTS result_revisions (
    fd_match_id INTEGER NOT NULL REFERENCES fixtures(fd_match_id),
    revision_at TEXT NOT NULL,
    home_goals INTEGER NOT NULL,
    away_goals INTEGER NOT NULL,
    outcome TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'match-history',
    PRIMARY KEY (fd_match_id, revision_at)
);
CREATE TABLE IF NOT EXISTS market_grades (
    fd_match_id INTEGER NOT NULL REFERENCES fixtures(fd_match_id),
    market TEXT NOT NULL,
    model_loss REAL NOT NULL,
    graded_at TEXT NOT NULL,
    PRIMARY KEY (fd_match_id, market)
);
CREATE TABLE IF NOT EXISTS backtest (
    competition TEXT NOT NULL,
    match_date TEXT NOT NULL,
    home TEXT NOT NULL,
    away TEXT NOT NULL,
    actual_home INTEGER NOT NULL,
    actual_away INTEGER NOT NULL,
    forecast_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT 'dc',
    PRIMARY KEY (competition, match_date, home, away, model_version)
);
CREATE TABLE IF NOT EXISTS market_validation (
    competition TEXT NOT NULL,
    market TEXT NOT NULL,
    n INTEGER NOT NULL,
    model_loss REAL,
    baseline_loss REAL,
    status TEXT NOT NULL,
    computed_at TEXT NOT NULL,
    PRIMARY KEY (competition, market)
);
CREATE TABLE IF NOT EXISTS evaluation_runs (
    competition TEXT NOT NULL,
    model_version TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    n INTEGER NOT NULL,
    accuracy REAL,
    logloss REAL,
    baseline_logloss REAL,
    brier REAL,
    rps REAL,
    ece REAL,
    draw_recall REAL,
    computed_at TEXT NOT NULL,
    PRIMARY KEY (competition, model_version, period_start, period_end)
);
CREATE INDEX IF NOT EXISTS idx_fixtures_kickoff ON fixtures (kickoff_utc);
"""

# AI-era tables (Phases 2-8). Kept separate from SCHEMA so every connect() can
# ensure them idempotently — DBs created before the AI integration, refreshed
# DBs, and fresh checkouts all get them without running init_db().
AI_SCHEMA = """
CREATE TABLE IF NOT EXISTS api_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    provider TEXT NOT NULL,
    endpoint TEXT NOT NULL,
    created_at TEXT NOT NULL,
    input_tokens INTEGER NOT NULL DEFAULT 0,
    output_tokens INTEGER NOT NULL DEFAULT 0,
    cached_input_tokens INTEGER NOT NULL DEFAULT 0,
    estimated_cost_usd REAL NOT NULL DEFAULT 0,
    success INTEGER NOT NULL DEFAULT 0,
    error_code TEXT
);
CREATE TABLE IF NOT EXISTS ai_analyses (
    analysis_id TEXT PRIMARY KEY,
    fd_match_id INTEGER NOT NULL REFERENCES fixtures(fd_match_id),
    created_at TEXT NOT NULL,
    forecast_cutoff TEXT NOT NULL,
    model_version TEXT NOT NULL,
    feature_version TEXT NOT NULL,
    context_json TEXT NOT NULL,
    analysis_json TEXT,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS provider_cache (
    provider TEXT NOT NULL,
    cache_key TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY (provider, cache_key)
);
CREATE TABLE IF NOT EXISTS challenger_evaluations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    n INTEGER NOT NULL,
    champion_logloss REAL,
    ai_logloss REAL,
    delta REAL,
    t_stat REAL,
    verdict TEXT NOT NULL,
    by_competition_json TEXT
);
"""


def connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(AI_SCHEMA)
    return conn


def ensure_team_crests(conn: sqlite3.Connection) -> None:
    conn.execute(
        """CREATE TABLE IF NOT EXISTS team_crests (
               league TEXT NOT NULL, team_fd TEXT NOT NULL, crest_url TEXT NOT NULL,
               updated_at TEXT NOT NULL, PRIMARY KEY (league, team_fd)
           )"""
    )


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA + AI_SCHEMA)
        migrations = {
            "matches": {
                "home_corners": "INTEGER",
                "away_corners": "INTEGER",
            },
            "predictions": {
                "p_over15": "REAL",
                "markets_json": "TEXT",
                "corners_json": "TEXT",
                "model_version": "TEXT",
            },
            "grades": {
                "brier_1x2": "REAL",
                "logloss_over15": "REAL",
                "model_version": "TEXT",
            },
            "backtest": {
                "model_version": "TEXT NOT NULL DEFAULT 'dc'",
            },
            "forecast_snapshots": {
                "forecast_id": "TEXT",
                "kickoff_utc": "TEXT",
                "competition": "TEXT",
                "home_team": "TEXT",
                "away_team": "TEXT",
                "feature_version": "TEXT",
                "predicted_score": "TEXT",
                "confidence": "TEXT",
                "original_probabilities_json": "TEXT",
                "ai_probabilities_json": "TEXT",
                "final_probabilities_json": "TEXT",
                "ai_analysis_id": "TEXT",
                "no_pick": "INTEGER NOT NULL DEFAULT 0",
            },
        }
        for table, columns in migrations.items():
            present = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}
            for name, declaration in columns.items():
                if name not in present:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")

        backtest_pk = [
            row["name"]
            for row in sorted(
                (row for row in conn.execute("PRAGMA table_info(backtest)") if row["pk"]),
                key=lambda row: row["pk"],
            )
        ]
        if backtest_pk != ["competition", "match_date", "home", "away", "model_version"]:
            conn.execute(
                """CREATE TABLE backtest_new (
                       competition TEXT NOT NULL,
                       match_date TEXT NOT NULL,
                       home TEXT NOT NULL,
                       away TEXT NOT NULL,
                       actual_home INTEGER NOT NULL,
                       actual_away INTEGER NOT NULL,
                       forecast_json TEXT NOT NULL,
                       created_at TEXT NOT NULL,
                       model_version TEXT NOT NULL DEFAULT 'dc',
                       PRIMARY KEY (competition, match_date, home, away, model_version)
                   )"""
            )
            conn.execute(
                """INSERT INTO backtest_new
                   (competition, match_date, home, away, actual_home, actual_away,
                    forecast_json, created_at, model_version)
                   SELECT competition, match_date, home, away, actual_home, actual_away,
                          forecast_json, created_at, model_version
                   FROM backtest"""
            )
            conn.execute("DROP TABLE backtest")
            conn.execute("ALTER TABLE backtest_new RENAME TO backtest")
