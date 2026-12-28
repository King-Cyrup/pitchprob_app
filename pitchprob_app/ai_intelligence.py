"""Build timestamped, source-tracked context for AI match analysis."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from ai_client import OpenRouterClient
from db import connect

import config
import importlib


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _team_form(
    conn,
    league: str,
    team: str,
    cutoff: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT match_date, home, away, home_goals, away_goals
           FROM matches
           WHERE league = ? AND match_date < ?
             AND (home = ? OR away = ?)
           ORDER BY match_date DESC
           LIMIT ?""",
        (league, cutoff[:10], team, team, limit),
    ).fetchall()
    form = []
    for row in rows:
        if row["home"] == team:
            goals_for = row["home_goals"]
            goals_against = row["away_goals"]
        else:
            goals_for = row["away_goals"]
            goals_against = row["home_goals"]
        form.append({
            "date": row["match_date"],
            "opponent": row["away"] if row["home"] == team else row["home"],
            "goals_for": goals_for,
            "goals_against": goals_against,
            "result": "W" if goals_for > goals_against else "L" if goals_for < goals_against else "D",
        })
    return form


def _head_to_head(
    conn,
    league: str,
    home: str,
    away: str,
    cutoff: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    rows = conn.execute(
        """SELECT match_date, home, away, home_goals, away_goals
           FROM matches
           WHERE league = ? AND match_date < ?
             AND ((home = ? AND away = ?) OR (home = ? AND away = ?))
           ORDER BY match_date DESC
           LIMIT ?""",
        (league, cutoff[:10], home, away, away, home, limit),
    ).fetchall()
    meetings = []
    for row in rows:
        meetings.append({
            "date": row["match_date"],
            "home": row["home"],
            "away": row["away"],
            "home_goals": row["home_goals"],
            "away_goals": row["away_goals"],
        })
    return meetings


def match_intelligence(
    *,
    match_id: int,
    competition: str,
    kickoff: str,
    forecast_cutoff: str,
    home: str,
    away: str,
    model_probabilities: dict[str, float],
    model_goals: dict[str, float | None],
    model_version: str,
    feature_version: str,
    form_home: list[dict[str, Any]],
    form_away: list[dict[str, Any]],
    h2h: list[dict[str, Any]],
    evidence_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    provider_label = {
        "espn": "ESPN",
        "sportmonks": "SportMonks v3",
    }.get((evidence_data or {}).get("provider") or "", "Evidence provider")
    injury_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No verified injury provider is configured.",
    }
    lineup_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No verified lineup provider is configured.",
    }
    missing_or_uncertain = ["verified tactical context"]
    if evidence_data and evidence_data.get("unavailable"):
        injury_module = {
            "status": "available",
            "source": f"{provider_label} sidelined data",
            "unavailable_players": evidence_data["unavailable"],
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("injury availability")

    if evidence_data and evidence_data.get("lineups"):
        lineup_module = {
            "status": "available",
            "source": f"{provider_label} lineups data",
            "lineup_players": evidence_data["lineups"],
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("confirmed lineups")

    # ── Signals beyond the local Dixon-Coles model ────────────────────────────
    # Bookmaker odds with implied probabilities: market consensus the model
    # cannot see. Advisory only — the decision engine never weights them.
    market_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No bookmaker odds available from the evidence provider.",
    }
    odds = (evidence_data or {}).get("odds") or {}
    if odds:
        market_module = {
            "status": "available",
            "source": f"{provider_label} bookmaker odds",
            "odds": odds,
            "note": "Market-implied probabilities are advisory evidence; the "
                    "decision engine never weights them directly.",
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("bookmaker odds")

    # Verified home/away splits ("teams mostly win at home" evidence).
    home_advantage_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No verified home/away splits from the evidence provider.",
    }
    records = (evidence_data or {}).get("records") or {}
    if records:
        home_advantage_module = {
            "status": "available",
            "source": f"{provider_label} home/away record splits",
            "splits": records,
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("verified home/away splits")

    # League standings context (rank, points, points-per-game).
    standings_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No verified league standings from the evidence provider.",
    }
    standings = (evidence_data or {}).get("standings") or {}
    if standings:
        standings_module = {
            "status": "available",
            "source": f"{provider_label} league standings",
            "table_rows": standings,
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("league standings")

    # Provider recent-form corroboration + head-to-head series summary.
    external_form_module: dict[str, Any] = {
        "status": "unavailable",
        "source": None,
        "as_of": None,
        "reason": "No provider recent-form corroboration available.",
    }
    team_form = (evidence_data or {}).get("team_form") or {}
    last_five = (evidence_data or {}).get("last_five") or {}
    h2h_series = (evidence_data or {}).get("h2h_series") or {}
    if team_form or last_five:
        external_form_module = {
            "status": "available",
            "source": f"{provider_label} recent form",
            "form_strings": team_form or None,
            "last_five_results": last_five or None,
            "h2h_series": h2h_series or None,
            "as_of": evidence_data.get("source_fetched_at") or forecast_cutoff,
        }
    else:
        missing_or_uncertain.append("provider recent-form corroboration")

    return {
        "match_id": str(match_id),
        "competition": competition,
        "kickoff": kickoff,
        "forecast_cutoff": forecast_cutoff,
        "teams": {"home": home, "away": away},
        "model": {
            "model_version": model_version,
            "feature_version": feature_version,
            "probabilities": model_probabilities,
            "goals": model_goals,
        },
        "modules": {
            "match": {
                "status": "available",
                "source": "PitchProb SQLite fixture and prediction records",
                "as_of": forecast_cutoff,
            },
            "team": {
                "status": "available",
                "source": "PitchProb finished-match history",
                "form_home": form_home,
                "form_away": form_away,
                "head_to_head": h2h,
                "as_of": forecast_cutoff,
            },
            "draw": {
                "status": "available",
                "source": "PitchProb scoreline/model probabilities",
                "draw_probability": model_probabilities.get("D"),
                "as_of": forecast_cutoff,
            },
            "form": {
                "status": "available",
                "source": "PitchProb finished-match history",
                "home": form_home,
                "away": form_away,
                "as_of": forecast_cutoff,
            },
            "model_review": {
                "status": "available",
                "source": "PitchProb existing prediction",
                "model_version": model_version,
                "probabilities": model_probabilities,
                "as_of": forecast_cutoff,
            },
            "injury": injury_module,
            "lineup": lineup_module,
            "market": market_module,
            "home_advantage": home_advantage_module,
            "standings": standings_module,
            "external_form": external_form_module,
            "tactical": {
                "status": "unavailable",
                "source": None,
                "as_of": None,
                "reason": "No verified tactical data provider is configured.",
            },
        },
        "missing_or_uncertain": sorted(missing_or_uncertain),
        "data_quality": {
            "forecast_cutoff_respected": True,
            "post_kickoff_history_excluded": True,
            "source_references_supplied": True,
        },
    }


def build_match_context(
    match_id: int,
    evidence_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    with connect() as conn:
        row = conn.execute(
            """SELECT f.fd_match_id, f.league, f.kickoff_utc, f.home, f.away,
                      f.updated_at, p.p_home, p.p_draw, p.p_away,
                      p.p_over25, p.p_btts, p.xg_home, p.xg_away,
                      p.model_version, p.created_at
               FROM fixtures f
               LEFT JOIN predictions p ON p.fd_match_id = f.fd_match_id
               WHERE f.fd_match_id = ?""",
            (match_id,),
        ).fetchone()
    if row is None:
        raise KeyError(f"Match {match_id} not found")
    if row["home"] is None or row["away"] is None:
        raise ValueError("Match team names are not normalized")
    if row["p_home"] is None:
        raise ValueError("Match has no existing model prediction")

    cutoff = row["created_at"] or row["updated_at"] or row["kickoff_utc"]
    cutoff_dt = datetime.fromisoformat(cutoff.replace("Z", "+00:00"))
    kickoff_dt = datetime.fromisoformat(row["kickoff_utc"].replace("Z", "+00:00"))
    if cutoff_dt >= kickoff_dt:
        raise ValueError("Forecast cutoff must be before kickoff")

    with connect() as conn:
        form_home = _team_form(conn, row["league"], row["home"], cutoff)
        form_away = _team_form(conn, row["league"], row["away"], cutoff)
        h2h = _head_to_head(conn, row["league"], row["home"], row["away"], cutoff)
        if evidence_data is None:
            provider = getattr(config, "EVIDENCE_PROVIDER", "espn")
            cache_row = conn.execute(
                """SELECT payload_json FROM provider_cache
                   WHERE provider = ? AND cache_key LIKE ?
                   ORDER BY fetched_at DESC LIMIT 1""",
                (provider, f"%{match_id}%",),
            ).fetchone()
            if cache_row:
                try:
                    cached_payload = json.loads(cache_row["payload_json"])
                    module = importlib.import_module(provider)
                    evidence_data = module.normalize_fixture(cached_payload)
                except Exception:
                    evidence_data = None

    probabilities = {
        "H": float(row["p_home"]),
        "D": float(row["p_draw"]),
        "A": float(row["p_away"]),
    }
    return match_intelligence(
        match_id=match_id,
        competition=row["league"],
        kickoff=row["kickoff_utc"],
        forecast_cutoff=cutoff,
        home=row["home"],
        away=row["away"],
        model_probabilities=probabilities,
        model_goals={
            "xg_home": row["xg_home"],
            "xg_away": row["xg_away"],
            "p_over25": row["p_over25"],
            "p_btts": row["p_btts"],
        },
        model_version=row["model_version"] or "dc",
        feature_version="dc-v1",
        form_home=form_home,
        form_away=form_away,
        h2h=h2h,
        evidence_data=evidence_data,
    )


def save_ai_analysis(
    *,
    match_id: int,
    context: dict[str, Any],
    analysis: dict[str, Any] | None,
    status: str,
) -> str:
    analysis_id = hashlib.sha256(
        (
            f"{match_id}:{context['forecast_cutoff']}:{_iso_now()}"
        ).encode("utf-8")
    ).hexdigest()
    model = context["model"]
    with connect() as conn:
        conn.execute(
            """INSERT INTO ai_analyses
               (analysis_id, fd_match_id, created_at, forecast_cutoff,
                model_version, feature_version, context_json, analysis_json, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                analysis_id,
                match_id,
                _iso_now(),
                context["forecast_cutoff"],
                model["model_version"],
                model["feature_version"],
                json.dumps(context, separators=(",", ":"), allow_nan=False),
                json.dumps(analysis, separators=(",", ":"), allow_nan=False) if analysis else None,
                status,
            ),
        )
    return analysis_id


def analyze_match(
    match_id: int,
    client: OpenRouterClient | None = None,
    evidence_data: dict[str, Any] | None = None,
) -> dict[str, Any]:
    context = build_match_context(match_id, evidence_data=evidence_data)
    ai_client_instance = client or OpenRouterClient()
    try:
        analysis = ai_client_instance.analyze_match(context)
        analysis_id = save_ai_analysis(
            match_id=match_id,
            context=context,
            analysis=analysis,
            status="completed",
        )
        return {
            "match_id": match_id,
            "analysis_id": analysis_id,
            "context": context,
            "analysis": analysis,
        }
    except Exception as err:
        save_ai_analysis(
            match_id=match_id,
            context=context,
            analysis={
                "error_type": type(err).__name__,
                "error_message": str(err),
            },
            status="failed",
        )
        raise
