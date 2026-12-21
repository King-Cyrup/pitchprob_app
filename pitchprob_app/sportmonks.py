"""SportMonks v3 football-data adapter."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

from config import (
    SPORTMONKS_API_BASE_URL,
    SPORTMONKS_API_KEY,
    SPORTMONKS_API_TOKEN,
)
from db import connect


class SportMonksConfigurationError(RuntimeError):
    pass


class SportMonksRequestError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _cache_get(provider: str, cache_key: str) -> dict[str, Any] | None:
    now = _utc_now().isoformat()
    with connect() as conn:
        row = conn.execute(
            """SELECT payload_json FROM provider_cache
               WHERE provider = ? AND cache_key = ? AND expires_at > ?""",
            (provider, cache_key, now),
        ).fetchone()
    if row is None:
        return None
    try:
        payload = json.loads(row["payload_json"])
    except (TypeError, json.JSONDecodeError):
        return None
    return payload if isinstance(payload, dict) else None


def _cache_put(
    provider: str,
    cache_key: str,
    payload: dict[str, Any],
    expires_at: datetime,
) -> None:
    with connect() as conn:
        conn.execute(
            """INSERT INTO provider_cache
               (provider, cache_key, fetched_at, expires_at, payload_json)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(provider, cache_key) DO UPDATE SET
                 fetched_at = excluded.fetched_at,
                 expires_at = excluded.expires_at,
                 payload_json = excluded.payload_json""",
            (
                provider,
                cache_key,
                _utc_now().isoformat(),
                expires_at.isoformat(),
                json.dumps(payload, separators=(",", ":"), allow_nan=False),
            ),
        )


class SportMonksClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 30,
        session: requests.Session | None = None,
    ) -> None:
        configured_key = api_key
        if configured_key is None:
            configured_key = SPORTMONKS_API_KEY or SPORTMONKS_API_TOKEN
        self.api_key = configured_key
        self.base_url = (base_url or SPORTMONKS_API_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.session = session or requests.Session()

    def check_ready(self) -> None:
        if not self.api_key:
            raise SportMonksConfigurationError(
                "SPORTMONKS_API_KEY is not configured. Set it as a server-side environment secret."
            )

    def get_fixtures_between(
        self,
        start_date: date,
        end_date: date,
        *,
        league_ids: list[int] | None = None,
        includes: str = "participants;sidelined;lineups",
    ) -> dict[str, Any]:
        self.check_ready()
        if end_date > start_date + timedelta(days=100):
            raise ValueError("SportMonks fixture date ranges cannot exceed 100 days.")

        cache_key = json.dumps(
            {
                "start": start_date.isoformat(),
                "end": end_date.isoformat(),
                "league_ids": sorted(set(league_ids or [])),
                "includes": includes,
            },
            sort_keys=True,
        )
        cached = _cache_get("sportmonks", cache_key)
        if cached is not None:
            return cached

        params: dict[str, Any] = {
            "api_token": self.api_key,
            "include": includes,
            "per_page": 50,
        }
        if league_ids:
            params["filters"] = "fixtureLeagues:" + ",".join(str(value) for value in sorted(set(league_ids)))

        try:
            response = self.session.get(
                f"{self.base_url}/fixtures/between/{start_date.isoformat()}/{end_date.isoformat()}",
                params=params,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as err:
            raise SportMonksRequestError("SportMonks fixture request failed.") from err
        if response.status_code >= 400:
            raise SportMonksRequestError(
                f"SportMonks fixture request failed with HTTP {response.status_code}."
            )
        try:
            payload = response.json()
        except ValueError as err:
            raise SportMonksRequestError("SportMonks returned invalid JSON.") from err
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise SportMonksRequestError("SportMonks fixture response has an invalid shape.")

        expires_at = datetime.combine(
            end_date + timedelta(days=1),
            datetime.min.time(),
            tzinfo=timezone.utc,
        )
        _cache_put("sportmonks", cache_key, payload, expires_at)
        return payload

    def get_fixture(self, fixture_id: int) -> dict[str, Any]:
        self.check_ready()
        cache_key = json.dumps({"fixture_id": fixture_id})
        cached = _cache_get("sportmonks", cache_key)
        if cached is not None:
            return cached

        try:
            response = self.session.get(
                f"{self.base_url}/fixtures/{fixture_id}",
                params={
                    "api_token": self.api_key,
                    "include": "participants;sidelined.sideline;sidelined.player;sidelined.type;lineups",
                },
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as err:
            raise SportMonksRequestError("SportMonks fixture detail request failed.") from err
        if response.status_code >= 400:
            raise SportMonksRequestError(
                f"SportMonks fixture detail request failed with HTTP {response.status_code}."
            )
        try:
            payload = response.json()
        except ValueError as err:
            raise SportMonksRequestError("SportMonks returned invalid JSON.") from err
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            raise SportMonksRequestError("SportMonks fixture detail response has an invalid shape.")

        expires_at = _utc_now() + timedelta(hours=24)
        _cache_put("sportmonks", cache_key, payload, expires_at)
        return payload


def cache_fixture_for_match(
    fixture_item: dict[str, Any],
    fd_match_id: int,
    expires_at: datetime,
) -> bool:
    """Cache one fixture payload under a key containing our fd_match_id.

    `build_match_context` looks SportMonks evidence up with
    `cache_key LIKE '%<fd_match_id>%'`, so the resolver writes per-match keys
    (`{"fd_match_id": ..., "fixture_id": ...}`) wrapping the fixture dict in
    the `{"data": ...}` shape `normalize_fixture` expects.
    """
    data = fixture_item.get("data") if isinstance(fixture_item, dict) else None
    if data is None and isinstance(fixture_item, dict):
        data = fixture_item
    if not isinstance(data, dict):
        return False
    cache_key = json.dumps(
        {"fd_match_id": fd_match_id, "fixture_id": data.get("id")},
        sort_keys=True,
    )
    _cache_put("sportmonks", cache_key, {"data": data}, expires_at)
    return True


def normalize_fixture(payload: dict[str, Any]) -> dict[str, Any]:
    data = payload.get("data")
    if not isinstance(data, dict):
        raise ValueError("SportMonks fixture payload is missing data.")

    participants = data.get("participants") or []
    participants_out = []
    if isinstance(participants, list):
        for participant in participants:
            if not isinstance(participant, dict):
                continue
            participants_out.append({
                "id": participant.get("id"),
                "name": participant.get("name") or participant.get("display_name"),
                "short_name": participant.get("short_name"),
                "position": participant.get("meta", {}).get("position")
                if isinstance(participant.get("meta"), dict)
                else None,
            })

    sidelined = data.get("sidelined") or []
    unavailable = []
    if isinstance(sidelined, list):
        for record in sidelined:
            if not isinstance(record, dict):
                continue
            player = record.get("player") or {}
            type_data = record.get("type") or {}
            sideline = record.get("sideline") or {}
            unavailable.append({
                "participant_id": record.get("participant_id"),
                "player_id": record.get("player_id"),
                "player_name": player.get("display_name") or player.get("common_name"),
                "status": type_data.get("name") or type_data.get("developer_name"),
                "category": sideline.get("category"),
                "start_date": sideline.get("start_date"),
                "end_date": sideline.get("end_date"),
            })

    lineups = data.get("lineups") or []
    lineup_players = []
    if isinstance(lineups, list):
        for lineup in lineups:
            if not isinstance(lineup, dict):
                continue
            player = lineup.get("player") or {}
            lineup_players.append({
                "participant_id": lineup.get("participant_id"),
                "player_id": lineup.get("player_id"),
                "player_name": player.get("display_name") or player.get("common_name"),
                "position": lineup.get("position"),
                "type": lineup.get("type"),
            })

    return {
        "provider": "sportmonks",
        "fixture_id": data.get("id"),
        "league_id": data.get("league_id"),
        "season_id": data.get("season_id"),
        "name": data.get("name"),
        "starting_at": data.get("starting_at"),
        "starting_at_timestamp": data.get("starting_at_timestamp"),
        "participants": participants_out,
        "unavailable": unavailable,
        "lineups": lineup_players,
        "data_quality": {
            "sidelined_available": isinstance(sidelined, list),
            "lineups_available": isinstance(lineups, list),
            "participants_available": isinstance(participants, list),
        },
        "source_fetched_at": _utc_now().isoformat(),
    }
