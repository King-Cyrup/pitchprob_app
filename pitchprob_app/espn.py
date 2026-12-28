"""ESPN public site-API adapter: free evidence source for the AI context.

Same contract as sportmonks.py: fetch upcoming fixtures for the configured
leagues, resolve them to our fd_match_ids (kickoff + normalized names, never
guessed), enrich each resolved event with lineups and sidelined players, and
cache one evidence payload per match in `provider_cache` under a key containing
the fd_match_id — which is exactly what `build_match_context` looks up.

Endpoints (all free, keyless, undocumented but stable):
  /apis/site/v2/sports/soccer/{slug}/scoreboard?dates=YYYYMMDD
  /apis/site/v2/sports/soccer/{slug}/summary?event={id}   (rosters = lineups)
  /apis/site/v2/sports/soccer/{slug}/injuries
"""

from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

import config


class ESPNRequestError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _resolve_name(name: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def _slug_for(league_code: str) -> str | None:
    entry = config.LEAGUES.get(league_code) or {}
    return entry.get("espn_slug")


class ESPNClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: float = 60,
        session: requests.Session | None = None,
    ) -> None:
        self.base_url = (
            base_url or "https://site.api.espn.com/apis/site/v2"
        ).rstrip("/")
        self.timeout_seconds = timeout_seconds
        if session is None:
            session = requests.Session()
            # ESPN tarpits requests with library-default User-Agents.
            session.headers["User-Agent"] = (
                "Mozilla/5.0 (compatible; PitchProb/1.0; football forecasts)"
            )
        self.session = session

    def check_ready(self) -> None:
        """ESPN's site API is keyless; nothing to configure."""

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            response = self.session.get(
                f"{self.base_url}{path}",
                params=params,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as err:
            raise ESPNRequestError("ESPN request failed.") from err
        if response.status_code >= 400:
            raise ESPNRequestError(f"ESPN request failed with HTTP {response.status_code}.")
        try:
            payload = response.json()
        except ValueError as err:
            raise ESPNRequestError("ESPN returned invalid JSON.") from err
        if not isinstance(payload, dict):
            raise ESPNRequestError("ESPN response has an invalid shape.")
        return payload

    # ── Fixtures ──────────────────────────────────────────────────────────────
    def get_fixtures_between(
        self,
        start_date: date,
        end_date: date,
        *,
        league_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Scoreboard events for each league across [start_date, end_date].

        The ESPN soccer scoreboard accepts a single YYYYMMDD date (a hyphen
        range returns HTTP 400), so the window is walked day by day and cached
        per league+date until the window ends — the same caching philosophy as
        the SportMonks client.
        """
        if end_date < start_date:
            raise ValueError("ESPN fixture end date is before the start date.")
        if (end_date - start_date).days > 100:
            raise ValueError("ESPN fixture date ranges cannot exceed 100 days.")

        items: list[dict[str, Any]] = []
        for league_code in sorted(set(league_codes or [])):
            slug = _slug_for(league_code)
            if not slug:
                continue  # league not covered by ESPN evidence
            day = start_date
            while day <= end_date:
                items.extend(self._scoreboard_events(slug, league_code, day))
                day += timedelta(days=1)
        return {"data": items}

    def _scoreboard_events(
        self, slug: str, league_code: str, day: date
    ) -> list[dict[str, Any]]:
        cache_key = json.dumps(
            {"kind": "scoreboard", "slug": slug, "date": day.isoformat()},
            sort_keys=True,
        )
        from db import connect

        with connect() as conn:
            row = conn.execute(
                "SELECT payload_json, expires_at FROM provider_cache "
                "WHERE provider = 'espn' AND cache_key = ? AND expires_at > ?",
                (cache_key, _utc_now().isoformat()),
            ).fetchone()
        if row is not None:
            try:
                cached = json.loads(row["payload_json"])
                if isinstance(cached, dict) and isinstance(cached.get("data"), list):
                    return cached["data"]
            except (ValueError, TypeError):
                pass

        payload = self._get_json(
            f"/sports/soccer/{slug}/scoreboard",
            {"dates": day.strftime("%Y%m%d")},
        )
        events = payload.get("events") if isinstance(payload, dict) else None
        items = [
            item for item in (_event_to_item(event, league_code) for event in events or [])
            if item is not None
        ]

        expires_at = datetime.combine(
            day + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc
        )
        with connect() as conn:
            conn.execute(
                """INSERT INTO provider_cache (provider, cache_key, payload_json, fetched_at, expires_at)
                   VALUES ('espn', ?, ?, ?, ?)
                   ON CONFLICT(provider, cache_key) DO UPDATE SET
                     payload_json = excluded.payload_json,
                     fetched_at = excluded.fetched_at,
                     expires_at = excluded.expires_at""",
                (cache_key, json.dumps({"data": items}), _utc_now().isoformat(), expires_at.isoformat()),
            )
        return items

    # ── Evidence enrichment ───────────────────────────────────────────────────
    def get_event_summary(self, league_code: str, event_id: str) -> dict[str, Any]:
        """Event summary (rosters = lineups) for one event.

        Cached briefly so a pre-kickoff refresh picks up newly confirmed
        lineups without hammering the endpoint.
        """
        slug = _slug_for(league_code)
        if not slug:
            return {}
        cache_key = json.dumps(
            {"kind": "summary", "slug": slug, "event_id": str(event_id)}, sort_keys=True
        )
        from db import connect

        with connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM provider_cache "
                "WHERE provider = 'espn' AND cache_key = ? AND expires_at > ?",
                (cache_key, _utc_now().isoformat()),
            ).fetchone()
        if row is not None:
            try:
                cached = json.loads(row["payload_json"])
                if isinstance(cached, dict):
                    return cached
            except (ValueError, TypeError):
                pass

        payload = self._get_json(f"/sports/soccer/{slug}/summary", {"event": str(event_id)})

        expires_at = _utc_now() + timedelta(hours=1)
        with connect() as conn:
            conn.execute(
                """INSERT INTO provider_cache (provider, cache_key, payload_json, fetched_at, expires_at)
                   VALUES ('espn', ?, ?, ?, ?)
                   ON CONFLICT(provider, cache_key) DO UPDATE SET
                     payload_json = excluded.payload_json,
                     fetched_at = excluded.fetched_at,
                     expires_at = excluded.expires_at""",
                (cache_key, json.dumps(payload), _utc_now().isoformat(), expires_at.isoformat()),
            )
        return payload

    def get_league_injuries(self, league_code: str) -> dict[str, Any]:
        """League-wide injury list; may be legitimately empty (ESPN coverage)."""
        slug = _slug_for(league_code)
        if not slug:
            return {"injuries": []}
        cache_key = json.dumps({"kind": "injuries", "slug": slug}, sort_keys=True)
        from db import connect

        with connect() as conn:
            row = conn.execute(
                "SELECT payload_json FROM provider_cache "
                "WHERE provider = 'espn' AND cache_key = ? AND expires_at > ?",
                (cache_key, _utc_now().isoformat()),
            ).fetchone()
        if row is not None:
            try:
                cached = json.loads(row["payload_json"])
                if isinstance(cached, dict):
                    return cached
            except (ValueError, TypeError):
                pass

        payload = self._get_json(f"/sports/soccer/{slug}/injuries")
        injuries = payload.get("injuries") if isinstance(payload, dict) else None

        expires_at = _utc_now() + timedelta(hours=12)
        with connect() as conn:
            conn.execute(
                """INSERT INTO provider_cache (provider, cache_key, payload_json, fetched_at, expires_at)
                   VALUES ('espn', ?, ?, ?, ?)
                   ON CONFLICT(provider, cache_key) DO UPDATE SET
                     payload_json = excluded.payload_json,
                     fetched_at = excluded.fetched_at,
                     expires_at = excluded.expires_at""",
                (
                    cache_key,
                    json.dumps({"injuries": injuries if isinstance(injuries, list) else []}),
                    _utc_now().isoformat(),
                    expires_at.isoformat(),
                ),
            )
        return {"injuries": injuries if isinstance(injuries, list) else []}


def _event_to_item(event: Any, league_code: str) -> dict[str, Any] | None:
    """Shape one scoreboard event so resolve_schedule_matches can match it."""
    if not isinstance(event, dict):
        return None
    competitions = event.get("competitions") or []
    competition = competitions[0] if competitions and isinstance(competitions[0], dict) else {}
    competitors = competition.get("competitors") or []

    home = away = None
    for competitor in competitors:
        if not isinstance(competitor, dict):
            continue
        team = competitor.get("team") or {}
        entry = {
            "id": competitor.get("id"),
            "name": team.get("displayName") or team.get("name"),
            "short_name": team.get("shortDisplayName") or team.get("abbreviation"),
            "form": competitor.get("form"),
        }
        if competitor.get("homeAway") == "home" and home is None:
            home = entry
        elif competitor.get("homeAway") == "away" and away is None:
            away = entry
    if not home or not away or not home.get("name") or not away.get("name"):
        return None

    raw_date = event.get("date") or competition.get("date")
    starts = _parse_espn_date(raw_date)
    if starts is None:
        return None

    return {
        "id": str(event.get("id") or competition.get("id") or ""),
        "league": league_code,
        "name": f"{home['name']} vs {away['name']}",
        "starting_at": starts.isoformat(),
        "starting_at_timestamp": int(starts.timestamp()),
        "status": ((competition.get("status") or {}).get("type") or {}).get("state"),
        "participants": [
            {"id": home["id"], "name": home["name"], "short_name": home["short_name"]},
            {"id": away["id"], "name": away["name"], "short_name": away["short_name"]},
        ],
        "home_team": home["name"],
        "away_team": away["name"],
    }


def _parse_espn_date(raw: Any) -> datetime | None:
    if not isinstance(raw, str) or not raw:
        return None
    text = raw.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _injury_status_text(record: dict[str, Any]) -> str:
    status = record.get("status")
    if isinstance(status, dict):
        return str(
            status.get("type")
            or status.get("description")
            or status.get("detail")
            or "Out"
        )
    if isinstance(status, str) and status:
        return status
    return "Out"


def build_evidence_item(
    item: dict[str, Any],
    summary: dict[str, Any],
    injuries_payload: dict[str, Any],
) -> dict[str, Any]:
    """Merge summary rosters + league injuries into one per-match evidence item.

    The result is stored under a key containing our fd_match_id (the shape
    `normalize_fixture` later reads back from `provider_cache`).
    """
    enriched = dict(item)
    if item.get("home_team"):
        home_key = _resolve_name(item["home_team"])
        away_key = _resolve_name(item["away_team"])
    else:
        parts = str(item.get("name") or "").split(" vs ")
        home_key = _resolve_name(parts[0]) if parts else ""
        away_key = _resolve_name(parts[1]) if len(parts) > 1 else ""

    # Lineups from the summary rosters (per side, with starter flags).
    lineups: list[dict[str, Any]] = []
    for group in (summary or {}).get("rosters") or []:
        if not isinstance(group, dict):
            continue
        team = group.get("team") or {}
        team_name = team.get("displayName") or ""
        team_key = _resolve_name(team_name)
        participant_id = team.get("id")
        if team_key not in (home_key, away_key):
            continue
        for player in group.get("roster") or []:
            if not isinstance(player, dict):
                continue
            athlete = player.get("athlete") or {}
            position = player.get("position") or {}
            lineups.append({
                "participant_id": participant_id,
                "player_id": athlete.get("id"),
                "player_name": athlete.get("displayName") or athlete.get("fullName"),
                "position": position.get("displayName") or position.get("name"),
                "type": "starter" if player.get("starter") else "substitute",
            })
    enriched["lineups"] = lineups

    # Injuries for the two participating teams only.
    unavailable: list[dict[str, Any]] = []
    for entry in (injuries_payload or {}).get("injuries") or []:
        if not isinstance(entry, dict):
            continue
        team = entry.get("team") or {}
        team_key = _resolve_name(team.get("displayName") or team.get("name"))
        if team_key not in (home_key, away_key):
            continue
        for record in entry.get("injuries") or []:
            if not isinstance(record, dict):
                continue
            athlete = record.get("athlete") or {}
            unavailable.append({
                "participant_id": team.get("id"),
                "player_id": athlete.get("id"),
                "player_name": athlete.get("displayName") or athlete.get("fullName"),
                "status": _injury_status_text(record),
                "category": None,
                "start_date": record.get("date") if isinstance(record.get("date"), str) else None,
                "end_date": None,
            })
    enriched["sidelined"] = unavailable
    enriched["lineups_available"] = bool(summary)
    enriched["injuries_available"] = bool((injuries_payload or {}).get("injuries"))
    return enriched


def cache_fixture_for_match(
    fixture_item: dict[str, Any],
    fd_match_id: int,
    expires_at: datetime,
) -> bool:
    """Cache one enriched evidence item under a key containing our fd_match_id."""
    data = fixture_item.get("data") if isinstance(fixture_item, dict) else None
    if data is None and isinstance(fixture_item, dict):
        data = fixture_item
    if not isinstance(data, dict):
        return False
    cache_key = json.dumps(
        {"fd_match_id": fd_match_id, "fixture_id": data.get("id")},
        sort_keys=True,
    )
    from db import connect

    with connect() as conn:
        conn.execute(
            """INSERT INTO provider_cache (provider, cache_key, payload_json, fetched_at, expires_at)
               VALUES ('espn', ?, ?, ?, ?)
               ON CONFLICT(provider, cache_key) DO UPDATE SET
                 payload_json = excluded.payload_json,
                 fetched_at = excluded.fetched_at,
                 expires_at = excluded.expires_at""",
            (cache_key, json.dumps({"data": data}), _utc_now().isoformat(), expires_at.isoformat()),
        )
    return True


def normalize_fixture(payload: dict[str, Any]) -> dict[str, Any]:
    """Normalize a cached evidence item into the shared AI-context shape."""
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("ESPN evidence payload is missing data.")

    participants_out = []
    for participant in data.get("participants") or []:
        if isinstance(participant, dict):
            participants_out.append({
                "id": participant.get("id"),
                "name": participant.get("name") or participant.get("display_name"),
                "short_name": participant.get("short_name"),
                "position": None,
            })

    unavailable = []
    for record in data.get("sidelined") or []:
        if isinstance(record, dict):
            unavailable.append({
                "participant_id": record.get("participant_id"),
                "player_id": record.get("player_id"),
                "player_name": record.get("player_name"),
                "status": record.get("status"),
                "category": record.get("category"),
                "start_date": record.get("start_date"),
                "end_date": record.get("end_date"),
            })

    lineup_players = []
    for lineup in data.get("lineups") or []:
        if isinstance(lineup, dict):
            lineup_players.append({
                "participant_id": lineup.get("participant_id"),
                "player_id": lineup.get("player_id"),
                "player_name": lineup.get("player_name"),
                "position": lineup.get("position"),
                "type": lineup.get("type"),
            })

    return {
        "provider": "espn",
        "fixture_id": data.get("id"),
        "league_id": data.get("league"),
        "season_id": None,
        "name": data.get("name"),
        "starting_at": data.get("starting_at"),
        "starting_at_timestamp": data.get("starting_at_timestamp"),
        "participants": participants_out,
        "unavailable": unavailable,
        "lineups": lineup_players,
        "data_quality": {
            "sidelined_available": bool(data.get("injuries_available")),
            "lineups_available": bool(data.get("lineups_available")),
            "participants_available": isinstance(data.get("participants"), list),
        },
        "source_fetched_at": _utc_now().isoformat(),
    }
