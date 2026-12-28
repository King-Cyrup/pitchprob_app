"""Background scheduler (design section 10.3).

Jobs, each with a minimum interval between successful runs:

- ``daily_pipeline``   international + club results, fixtures, train, predict,
                       grade (once per UTC day)
- ``lineup_refresh``   resolve upcoming fixtures against SportMonks and cache
                       per-match lineup/sidelined evidence so AI analysis has
                       it (defaults to every 12h)
- ``ai_batch``               analyze eligible upcoming fixtures (``ai_pipeline`` is
                             idempotent and re-bills nothing for cached analyses;
                             the AI client enforces the daily/spend caps)
- ``challenger_evaluation``  paired champion vs AI-assisted comparison over graded
                             out-of-sample snapshots, recorded as history (§12.4)
- ``monitoring``             model monitoring (defaults to weekly)

Duplicate prevention: a lock file (stale after 24h) allows one scheduler
process; ``scheduler_state`` records the last success/attempt per job so
failed jobs retry on a later tick. ``run_once`` suits cron/Task Scheduler;
``run_forever`` runs a persistent worker loop.
"""

from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable

import config
import db

STATE_TABLE = """
CREATE TABLE IF NOT EXISTS scheduler_state (
    job TEXT PRIMARY KEY,
    last_success TEXT,
    last_attempt TEXT,
    last_status TEXT NOT NULL,
    detail TEXT
);
"""

LOCK_MAX_AGE_HOURS = 24


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


# ── scheduler_state ───────────────────────────────────────────────────────────

def _ensure_state_table(conn) -> None:
    conn.execute(STATE_TABLE)


def _record(job: str, status: str, detail: str, success: bool, now: datetime | None = None) -> None:
    now = _iso(now or _utcnow())
    with db.connect() as conn:
        _ensure_state_table(conn)
        row = conn.execute("SELECT last_success FROM scheduler_state WHERE job = ?", (job,)).fetchone()
        previous = row["last_success"] if row else None
        conn.execute(
            """INSERT INTO scheduler_state (job, last_success, last_attempt, last_status, detail)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(job) DO UPDATE SET
                 last_success = excluded.last_success,
                 last_attempt = excluded.last_attempt,
                 last_status = excluded.last_status,
                 detail = excluded.detail""",
            (job, now if success else previous, now, status, detail),
        )


def _last_success(job: str) -> datetime | None:
    with db.connect() as conn:
        _ensure_state_table(conn)
        row = conn.execute("SELECT last_success FROM scheduler_state WHERE job = ?", (job,)).fetchone()
    if row is None or row["last_success"] is None:
        return None
    try:
        return datetime.fromisoformat(str(row["last_success"]))
    except ValueError:
        return None


# ── lock file (duplicate-scheduler prevention) ────────────────────────────────

def _lock_path():
    return config.DATA_DIR / "scheduler.lock"


def acquire_lock(max_age_hours: float = LOCK_MAX_AGE_HOURS) -> bool:
    """Create the lock file exclusively. A stale lock (older than max age, e.g.
    left by a crashed process) is broken; a live one refuses the start."""
    path = _lock_path()
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    entry = json.dumps({"pid": os.getpid(), "acquired_at": _iso(_utcnow())})
    try:
        handle = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        try:
            age = _utcnow().timestamp() - path.stat().st_mtime
        except OSError:
            return False
        if age > max_age_hours * 3600:
            try:
                path.unlink()
            except OSError:
                return False
            return acquire_lock(max_age_hours)
        return False
    else:
        with os.fdopen(handle, "w", encoding="utf-8") as fp:
            fp.write(entry)
        return True


def release_lock() -> None:
    try:
        _lock_path().unlink()
    except OSError:
        pass


# ── jobs ──────────────────────────────────────────────────────────────────────

def run_daily_pipeline() -> tuple[int, list[str]]:
    """The `daily` CLI stages: data refresh, training, prediction, grading.

    Returns (failed_count, errored stage labels). Prints progress as it goes.
    """
    from load_history import load_history
    from modeling import train_all
    from predict import grade_predictions, make_predictions
    from sync_fixtures import load_international_results, sync_fixtures

    stages = [
        ("1/6 international results", load_international_results),
        ("2/6 club results", lambda: load_history(config.seasons_to_load())),
        ("3/6 fixtures", sync_fixtures),
        ("4/6 train", train_all),
        ("5/6 predict", make_predictions),
        ("6/6 grade", grade_predictions),
    ]
    failed = 0
    errored: list[str] = []
    for label, fn in stages:
        print(label)
        try:
            fn()
        except Exception as err:
            import traceback

            traceback.print_exc()
            failed += 1
            errored.append(f"{label}: {type(err).__name__}: {err}")
    return failed, errored


def _resolve_name(name: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def resolve_schedule_matches(
    payload: dict[str, Any],
    fixtures: list[dict[str, Any]],
    kickoff_tolerance_hours: float = 2.0,
    team_names_match: Any | None = None,
) -> list[tuple[int, dict[str, Any]]]:
    """Match between-window fixture items to our fixtures.

    A match requires the same kickoff (within tolerance) and both team names
    equal after normalization — or, when `team_names_match(ours, theirs)` is
    supplied, accepted by that comparator (ESPN display names differ from our
    model names: "Hull" vs "Hull City", "Man City" vs "Manchester City").
    Unresolved fixtures are skipped — never guessed.
    """
    items = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return []

    indexed: dict[tuple[str, str], list[tuple[datetime, dict[str, Any]]]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "")
        if " vs " not in name:
            continue
        sm_home, sm_away = (part.strip() for part in name.split(" vs ", 1))
        starts = _sm_start_datetime(item)
        if starts is None:
            continue
        key = (_resolve_name(sm_home), _resolve_name(sm_away))
        indexed.setdefault(key, []).append((starts, item))

    def names_equal(ours: str, theirs: str) -> bool:
        return ours == theirs

    compare = team_names_match or names_equal

    matches: list[tuple[int, dict[str, Any]]] = []
    for fixture in fixtures:
        home = _resolve_name(fixture.get("home"))
        away = _resolve_name(fixture.get("away"))
        if not home or not away:
            continue
        kickoff = fixture.get("kickoff_dt")
        if not isinstance(kickoff, datetime):
            continue
        for (sm_home, sm_away), candidates in indexed.items():
            if not (compare(home, sm_home) and compare(away, sm_away)):
                continue
            for starts, item in candidates:
                delta = abs((starts - kickoff).total_seconds())
                if delta <= kickoff_tolerance_hours * 3600:
                    matches.append((int(fixture["fd_match_id"]), item))
                    break
    return matches


def _sm_start_datetime(item: dict[str, Any]) -> datetime | None:
    timestamp = item.get("starting_at_timestamp")
    if isinstance(timestamp, (int, float)) and timestamp > 0:
        return datetime.fromtimestamp(timestamp, tz=timezone.utc)
    starting_at = item.get("starting_at")
    if isinstance(starting_at, str) and starting_at.strip():
        try:
            parsed = datetime.fromisoformat(starting_at.strip().replace("T", " "))
            return parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def _upcoming_fixtures(days_ahead: int) -> list[dict[str, Any]]:
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT fd_match_id, league, home, away, kickoff_utc
               FROM fixtures
               WHERE status IN ('SCHEDULED', 'TIMED')
                 AND home IS NOT NULL AND away IS NOT NULL
                 AND kickoff_utc BETWEEN datetime('now') AND datetime('now', ?)
               ORDER BY kickoff_utc""",
            (f"+{days_ahead} days",),
        ).fetchall()
    fixtures = []
    for row in rows:
        try:
            kickoff = datetime.fromisoformat(str(row["kickoff_utc"]).replace("Z", "+00:00"))
        except ValueError:
            continue
        if kickoff.tzinfo is None:
            kickoff = kickoff.replace(tzinfo=timezone.utc)
        fixtures.append({
            "fd_match_id": row["fd_match_id"],
            "league": row["league"],
            "home": row["home"],
            "away": row["away"],
            "kickoff_dt": kickoff,
        })
    return fixtures


def run_lineup_refresh() -> tuple[bool, str]:
    """Fetch evidence for the upcoming window and cache it per match.

    Dispatches on config.EVIDENCE_PROVIDER: "espn" (free, keyless) by default,
    or "sportmonks" (paid). Resolved fixtures get a per-match cache entry keyed
    by our fd_match_id, which is what `build_match_context` looks up.
    """
    import espn
    import sportmonks

    provider = (getattr(config, "EVIDENCE_PROVIDER", "espn") or "espn").strip().lower()
    if provider == "espn":
        client = espn.ESPNClient()
        client.check_ready()
    else:
        if not (config.SPORTMONKS_API_KEY or config.SPORTMONKS_API_TOKEN):
            return False, "SportMonks not configured - lineup evidence unavailable."
        client = sportmonks.SportMonksClient()

    start = _utcnow().date()
    end = start + timedelta(days=config.FIXTURE_DAYS_AHEAD)
    fixtures = _upcoming_fixtures(config.FIXTURE_DAYS_AHEAD)
    if not fixtures:
        return True, "No upcoming fixtures in the window."

    if provider == "espn":
        league_codes = sorted({str(f["league"]) for f in fixtures if f.get("league")})
        payload = client.get_fixtures_between(start, end, league_codes=league_codes)
        matches = resolve_schedule_matches(
            payload, fixtures, team_names_match=espn.names_match
        )
    else:
        payload = client.get_fixtures_between(start, end)
        matches = resolve_schedule_matches(payload, fixtures)
    expires_at = datetime.combine(end + timedelta(days=1), datetime.min.time(), tzinfo=timezone.utc)

    cache_fixture = (
        espn.cache_fixture_for_match if provider == "espn" else sportmonks.cache_fixture_for_match
    )
    cached = 0
    standings_by_league: dict[str, dict[str, dict[str, Any]]] = {}
    for fd_match_id, item in matches:
        if provider == "espn" and item.get("id"):
            league_code = str(item.get("league"))
            try:
                summary = client.get_event_summary(league_code, str(item["id"]))
            except espn.ESPNRequestError:
                summary = {}  # lineups unavailable for this pass; still cache the rest
            try:
                injuries = client.get_league_injuries(league_code)
            except espn.ESPNRequestError:
                injuries = {"injuries": []}
            team_records: dict[str, dict[str, Any]] = {}
            for participant in item.get("participants") or []:
                team_id = str(participant.get("id") or "")
                if team_id:
                    team_records[team_id] = client.get_team_record(league_code, team_id)
            if league_code not in standings_by_league:
                standings_by_league[league_code] = client.get_league_standings(league_code)
            item = espn.build_evidence_item(
                item,
                summary,
                injuries,
                team_records=team_records,
                standings_rows=standings_by_league[league_code],
            )
        if cache_fixture(item, fd_match_id, expires_at):
            cached += 1
    label = "ESPN" if provider == "espn" else "SportMonks"
    return True, f"{cached}/{len(fixtures)} upcoming fixtures matched with {label} evidence."


def run_ai_batch() -> tuple[bool, str]:
    import ai_pipeline

    summary = ai_pipeline.run_batch()
    parts = [f"analyzed {len(summary['analyzed'])}"]
    if summary["skipped_cached"]:
        parts.append(f"cached {len(summary['skipped_cached'])}")
    if summary["failed"]:
        parts.append(f"failed {len(summary['failed'])}")
    if summary["stopped"]:
        parts.append(f"stopped: {summary['stopped']}")
    ok = not summary["failed"] and not summary["stopped"]
    return ok, "; ".join(parts)


def run_monitoring_job() -> tuple[bool, str]:
    from evaluate import run_monitoring

    run_monitoring()
    return True, "monitoring run complete"


# ── tick loop ─────────────────────────────────────────────────────────────────

JOB_INTERVALS: dict[str, float] = {
    "daily_pipeline": 24 * 60,      # minutes
    "lineup_refresh": config.SCHEDULER_LINEUP_MINUTES,
    "ai_batch": config.SCHEDULER_AI_BATCH_MINUTES,
    "challenger_evaluation": config.SCHEDULER_CHALLENGER_MINUTES,
    "monitoring": config.SCHEDULER_MONITORING_MINUTES,
}


def _run_daily_pipeline_job() -> tuple[bool, str]:
    failed, errored = run_daily_pipeline()
    if failed:
        return False, "; ".join(errored)
    return True, "pipeline complete"


def _run_challenger_job() -> tuple[bool, str]:
    import challenger

    return challenger.run_challenger_evaluation()


JOB_RUNNERS: dict[str, Callable[[], tuple[bool, str]]] = {
    "daily_pipeline": _run_daily_pipeline_job,
    "lineup_refresh": run_lineup_refresh,
    "ai_batch": run_ai_batch,
    "challenger_evaluation": _run_challenger_job,
    "monitoring": run_monitoring_job,
}


def _due(job: str, now: datetime, intervals: dict[str, float], last_success_map: dict[str, datetime | None]) -> bool:
    last = last_success_map.get(job)
    if last is None:
        return True
    return now - last >= timedelta(minutes=intervals.get(job, 60))


def tick(
    now: datetime | None = None,
    runners: dict[str, Callable[[], tuple[bool, str]]] | None = None,
    intervals: dict[str, float] | None = None,
) -> list[dict[str, Any]]:
    """Run every due job once. Returns a result record per job."""
    now = now or _utcnow()
    runners = runners if runners is not None else JOB_RUNNERS
    intervals = intervals if intervals is not None else JOB_INTERVALS

    last_success_map = {job: _last_success(job) for job in runners}
    results = []
    for job, runner in runners.items():
        if not _due(job, now, intervals, last_success_map):
            results.append({"job": job, "status": "skipped", "detail": "not due"})
            continue
        print(f"[scheduler] {now.strftime('%Y-%m-%d %H:%M')} running {job}")
        try:
            ok, detail = runner()
            status = "ok" if ok else "error"
        except Exception as err:
            ok, detail = False, f"{type(err).__name__}: {err}"
            status = "error"
        _record(job, status, detail, success=ok, now=now)
        print(f"[scheduler] {job}: {status} - {detail}")
        results.append({"job": job, "status": status, "detail": detail})
    return results


def run_once() -> None:
    """One tick - suitable for cron / Windows Task Scheduler."""
    if not acquire_lock():
        print("[scheduler] another scheduler instance holds the lock; skipping tick")
        return
    try:
        tick()
    finally:
        release_lock()


def run_forever(tick_minutes: float | None = None) -> None:
    """Persistent worker loop."""
    tick_minutes = tick_minutes if tick_minutes is not None else config.SCHEDULER_TICK_MINUTES
    if not acquire_lock():
        raise SystemExit("[scheduler] another scheduler instance is already running (lock file present)")
    print(f"[scheduler] running every {tick_minutes:g} minutes; Ctrl+C to stop")
    try:
        while True:
            try:
                tick()
            except Exception:
                import traceback

                traceback.print_exc()
            time.sleep(tick_minutes * 60)
    finally:
        release_lock()
