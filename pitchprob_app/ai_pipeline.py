"""AI pipeline glue: analysis -> decision engine -> immutable snapshot version.

`predict.py` writes the pre-kickoff snapshot with the AI columns empty. When an
AI analysis completes (on-demand endpoint, CLI, or batch runner), this module
records the deterministic decision as a NEW row in `forecast_snapshots` —
existing rows are never mutated, per the immutable-snapshot architecture.
Grading already selects the latest snapshot created before kickoff, so the
AI-assisted version automatically becomes the graded forecast.

Idempotency: a snapshot version is keyed to its `ai_analysis_id`; re-recording
the same analysis never creates a duplicate version.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import db
import config
import decision_engine


def _utcnow() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def _completed_analysis(conn, match_id: int, forecast_cutoff: str):
    return conn.execute(
        """SELECT analysis_id, analysis_json FROM ai_analyses
           WHERE fd_match_id = ? AND forecast_cutoff = ? AND status = 'completed'
           ORDER BY created_at DESC LIMIT 1""",
        (match_id, forecast_cutoff),
    ).fetchone()


def record_decision(
    match_id: int,
    client: Any | None = None,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Analyze (or reuse) a match's AI analysis, gate it, and persist the decision.

    Reuses the latest completed analysis for the current forecast cutoff instead
    of re-billing the AI provider. Raises KeyError/ValueError from context building,
    ai_client errors from the client, and ValueError for malformed AI output.
    """
    import ai_intelligence

    if context is None:
        context = ai_intelligence.build_match_context(match_id)
    cutoff = context["forecast_cutoff"]

    with db.connect() as conn:
        row = _completed_analysis(conn, match_id, cutoff)
    if row is not None and row["analysis_json"]:
        analysis = json.loads(row["analysis_json"])
        analysis_id = row["analysis_id"]
        reused = True
    else:
        result = ai_intelligence.analyze_match(match_id, client=client)
        analysis = result["analysis"]
        analysis_id = result["analysis_id"]
        reused = False

    decision = decision_engine.validate_decision(
        model_probabilities=context["model"]["probabilities"],
        ai_analysis=analysis,
        context=context,
    )

    forecast_id = _persist_ai_snapshot(match_id, analysis_id, decision)
    return {
        "match_id": match_id,
        "analysis_id": analysis_id,
        "analysis": analysis,
        "decision": decision,
        "analysis_reused": reused,
        "snapshot_forecast_id": forecast_id,
    }


def _persist_ai_snapshot(match_id: int, analysis_id: str, decision: dict[str, Any]) -> str | None:
    """Insert a new immutable snapshot version carrying the AI decision.

    Returns the new (or existing) forecast_id, or None when the match has no
    pre-kickoff snapshot yet (`predict` must run first) or when this analysis
    is already recorded.
    """
    with db.connect() as conn:
        existing = conn.execute(
            "SELECT forecast_id FROM forecast_snapshots WHERE ai_analysis_id = ? LIMIT 1",
            (analysis_id,),
        ).fetchone()
        if existing is not None:
            return existing["forecast_id"]

        base = conn.execute(
            """SELECT * FROM forecast_snapshots
               WHERE fd_match_id = ? ORDER BY created_at DESC LIMIT 1""",
            (match_id,),
        ).fetchone()
        if base is None:
            return None

        forecast_id = hashlib.sha256(f"{match_id}:{analysis_id}".encode()).hexdigest()
        ai_probs = decision["ai_probabilities"]
        conn.execute(
            """INSERT INTO forecast_snapshots
                   (fd_match_id, created_at, forecast_id, kickoff_utc, competition,
                    home_team, away_team, feature_version, predicted_score, confidence,
                    model_trained_at, model_version, p_home, p_draw, p_away,
                    p_over15, p_over25, p_btts, xg_home, xg_away,
                    markets_json, corners_json,
                    original_probabilities_json, ai_probabilities_json,
                    final_probabilities_json, ai_analysis_id, no_pick)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                       ?, ?, ?, ?, ?, ?, ?)""",
            (
                base["fd_match_id"], _utcnow(), forecast_id,
                base["kickoff_utc"], base["competition"],
                base["home_team"], base["away_team"],
                base["feature_version"], base["predicted_score"], base["confidence"],
                base["model_trained_at"], base["model_version"],
                base["p_home"], base["p_draw"], base["p_away"],
                base["p_over15"], base["p_over25"], base["p_btts"],
                base["xg_home"], base["xg_away"],
                base["markets_json"], base["corners_json"],
                base["original_probabilities_json"],
                json.dumps(ai_probs, separators=(",", ":"), allow_nan=False)
                if ai_probs is not None else None,
                json.dumps(
                    decision["final_probabilities"],
                    separators=(",", ":"), allow_nan=False,
                ),
                analysis_id,
                1 if decision["no_pick"] else 0,
            ),
        )
        return forecast_id


def eligible_matches() -> list[int]:
    """Upcoming fixtures with a prediction and a snapshot, in kickoff order.

    Only fixtures kicking off within `AI_BATCH_KICKOFF_WINDOW_HOURS` are
    eligible: lineup and late-news evidence is only meaningful close to kickoff,
    and a far-out fixture would be re-billed at its next forecast cutoff anyway.
    Read at call time so tests and deployments can tune it via config/.env.
    """
    window_hours = int(getattr(config, "AI_BATCH_KICKOFF_WINDOW_HOURS", 48))
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT f.fd_match_id
               FROM fixtures f
               JOIN predictions p ON p.fd_match_id = f.fd_match_id
               JOIN forecast_snapshots s ON s.fd_match_id = f.fd_match_id
               WHERE f.status IN ('SCHEDULED', 'TIMED')
                 AND f.kickoff_utc > datetime('now')
                 AND f.kickoff_utc <= datetime('now', ?)
               GROUP BY f.fd_match_id
               ORDER BY f.kickoff_utc""",
            (f"+{window_hours} hours",),
        ).fetchall()
    return [row["fd_match_id"] for row in rows]


def run_batch(client: Any | None = None, limit: int | None = None) -> dict[str, Any]:
    """Analyze eligible upcoming fixtures until the batch limit or the daily
    AI budget is exhausted (design section 10.1). Eligibility is limited to
    fixtures inside the kickoff window (config.AI_BATCH_KICKOFF_WINDOW_HOURS).

    Fixtures whose current-cutoff analysis already exists are re-gated and
    re-recorded idempotently but never re-billed. Stops the whole batch on
    usage-limit or configuration errors; per-match request errors are recorded
    and the batch continues.
    """
    import ai_client

    analyzed: list[int] = []
    skipped: list[int] = []
    failed: list[dict[str, Any]] = []
    stopped: str | None = None

    for match_id in eligible_matches():
        if limit is not None and len(analyzed) >= limit:
            break
        try:
            result = record_decision(match_id, client=client)
        except (ai_client.AIUsageLimitError, ai_client.AIConfigurationError) as err:
            stopped = f"{type(err).__name__}: {err}"
            break
        except Exception as err:  # per-match failure, keep going
            failed.append({"match_id": match_id, "error": f"{type(err).__name__}: {err}"})
            continue
        if result["analysis_reused"]:
            skipped.append(match_id)
        else:
            analyzed.append(match_id)

    return {
        "analyzed": analyzed,
        "skipped_cached": skipped,
        "failed": failed,
        "stopped": stopped,
    }
