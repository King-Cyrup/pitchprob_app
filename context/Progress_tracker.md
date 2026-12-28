# Progress Tracker

Update this file whenever the current phase, active feature, or implementation state changes.

## Current Phase
Phase 7: API & System Integration — code-complete; AI provider switched to OpenRouter (2026-12-28), live validation pending first funded run.

## Current Goal
1. ~~Connect `predict.py` snapshot writing to store original, AI, final probabilities, analysis IDs, and NO PICK status.~~ Done (verified in working tree).
2. ~~Hook up SportMonks fixture evidence into `ai_intelligence.py`~~ Done (verified in working tree).
3. ~~Add the Section 13 FastAPI endpoints~~ Done (verified; covered by `test_ai_and_prediction_endpoints`).
4. ~~Update `/api/matches/{match_id}` to expose the 6-point analysis breakdown~~ Done.
5. ~~Add CLI subcommands `ai-analyze` and `ai-status`~~ Done.
6. ~~Add unit/integration tests for new endpoints and pipelines~~ Done (56 passed, 1 skipped).
7. ~~Live end-to-end AI validation on a real fixture~~ — provider switched to OpenRouter (2026-12-28); validate on first real run now that the user has OpenRouter credit.

## Completed
- **Phase 1: Repository & Architecture Audit**: Completed.
- **Phase 2: Grok Integration (`ai_grok.py`)**: Completed. Daily request limit (13), monthly spend limit ($5), caching, token tracking, `api_usage` logging (verified: failed call logged with HTTP_403).
- **Phase 3: AI Intelligence Engine (`ai_intelligence.py`)**: Completed.
- **Phase 4: Model Integration (`ensemble.py`, `decide.py`)**: Completed.
- **Phase 5: Decision engine (`decision_engine.py`)**: Completed.
- **SportMonks Adapter (`sportmonks.py`)**: Completed.
- **Database Schema Migrations (`db.py`)**: Completed. `connect()` now self-heals AI-era tables (`api_usage`, `ai_analyses`, `provider_cache`) idempotently on every connection, so pre-AI/refreshed DBs work without `init_db()`.
- **Phase 7 implementation & tests**: Completed (2026-12-21). All six Section 13 endpoints, CLI `ai-analyze`/`ai-status`, snapshot AI columns, SportMonks context hookup verified in working tree; full suite green.
- **Repo merge conflict resolution**: Completed (2026-12-21). Merge of 75db24b (2026-12-20 data refresh) resolved by taking theirs: fresher models (trained 2026-12-20), 555 fixtures (12 upcoming), identical schemas.

## In Progress
- Live AI validation (Step 2): provider is now OpenRouter; run `python cli.py ai-analyze <match_id>` once `OPENROUTER_API_KEY` is set in `.env`. Everything up to the HTTP call is verified, and mocked tests cover the full path.

## Completed
- **Phase 1: Repository & Architecture Audit**: Completed.
- **Phase 2: Grok Integration (`ai_grok.py`)**: Completed. Daily request limit (13), monthly spend limit ($5), caching, token tracking, `api_usage` logging (verified: failed call logged with HTTP_403).
- **Phase 3: AI Intelligence Engine (`ai_intelligence.py`)**: Completed.
- **Phase 4: Model Integration (`ensemble.py`, `decide.py`)**: Completed.
- **Phase 5: Decision engine (`decision_engine.py`)**: Completed.
- **SportMonks Adapter (`sportmonks.py`)**: Completed.
- **Database Schema Migrations (`db.py`)**: Completed. `connect()` now self-heals AI-era tables (`api_usage`, `ai_analyses`, `provider_cache`) idempotently on every connection, so pre-AI/refreshed DBs work without `init_db()`.
- **Phase 7 implementation & tests**: Completed (2026-12-21). All six Section 13 endpoints, CLI `ai-analyze`/`ai-status`, snapshot AI columns, SportMonks context hookup verified in working tree; full suite green.
- **Repo merge conflict resolution**: Completed (2026-12-21). Merge of 75db24b (2026-12-20 data refresh) resolved by taking theirs: fresher models (trained 2026-12-20), 555 fixtures (12 upcoming), identical schemas.
- **Phase 2-7 committed**: Completed (2026-12-21, commit `aeca52b`, 18 files).
- **AI pipeline glue (`ai_pipeline.py`)**: Completed (2026-12-21). Implements design §10.1: `record_decision()` reuses the completed analysis for the current forecast cutoff (no re-billing), gates it through the decision engine, and persists the decision as a NEW immutable `forecast_snapshots` row (idempotent per `ai_analysis_id`; base rows never mutated). `run_batch()` / `eligible_matches()` analyze all eligible upcoming fixtures, skip cached analyses, stop the whole batch on usage-limit/configuration errors, and continue past per-match request errors.
- **Pipeline wiring**: Completed (2026-12-21). `POST /api/ai/analyze/{match_id}` now persists decisions via `ai_pipeline.record_decision` (response adds `snapshot_forecast_id`); CLI `ai-analyze` persists decisions and gained `--all` for batch analysis of the eligible slate. Tests: 60 passed, 1 skipped (new tests for snapshot versioning/immutability, batch skip/stop semantics, per-match failure isolation, CLI persistence).

- **Next.js AI analysis UI (Phase 8, design §14.2)**: Completed (2026-12-21). New "AI analysis" tab on the match detail page (`AiAnalysisPanel`): model → AI-suggested → final probability ledger, NO PICK state with missing-evidence list, Grok evidence block (supporting/challenging factors, draw observations), data-quality indicators, analysis timestamp and model version, advisory disclaimer. On-demand workflow (§10.2): "Run AI analysis" client button → Next route handler proxy (`/api/ai/analyze/[id]`) → FastAPI → Grok, with working/error states and friendly failure messages. Verified end-to-end in a browser (desktop + mobile screenshots): empty state, button flow, and the real 403 no-credits error path all render correctly. Web typecheck and `next build` pass; Python suite 60 passed, 1 skipped.

- **Scheduler / background jobs (Phase 8, design §10.3)**: Completed (2026-12-21). New `scheduler.py`: four jobs — daily pipeline (shared runner now also used by `cli daily`), SportMonks lineup refresh, AI batch, monitoring — each with a minimum-success interval recorded in `scheduler_state`; a 24h-stale-broken lock file prevents duplicate schedulers; `cli scheduler` runs a persistent loop, `--once` suits cron/Task Scheduler. Fixed a real integration gap: nothing populated the SportMonks provider cache in production — `run_lineup_refresh` now resolves upcoming fixtures to SportMonks (kickoff + normalized-name match, unresolved fixtures skipped, never guessed) and caches per-match payloads under keys containing our `fd_match_id`, which is exactly what `build_match_context` looks up (`sportmonks.cache_fixture_for_match`). Config knobs `SCHEDULER_*`; tests: 64 passed, 1 skipped.

- **Production hardening (Phase 8, design §3.1/§15)**: Completed (2026-12-21). `render.yaml` defines the Render backend service with a persistent SQLite disk (`PITCHPROB_DATA_DIR`, new env override in `config.py`) and `SCHEDULER_IN_PROCESS=1` — the scheduler runs as a daemon thread inside the API process (off by default locally, lock-file guarded); frontend deploys to Vercel (`web/.env.example` documents `API_BASE_URL`/credentials); README deployment section added. Rate limiting on the expensive AI endpoint (`POST /api/ai/analyze/{match_id}`): per-client 12/hour in-memory limiter (`AI_ANALYZE_RATE_LIMIT`), tested (67 passed, 1 skipped).

- **Grok credit saving — kickoff-window gate (2026-12-25)**: Completed. Problem: `forecast_cutoff` is the prediction row's `created_at`, so every `daily` run staled every fixture's cached analysis and the hourly `ai_batch` re-billed the whole 7-day slate daily until the 13-request cap absorbed it. Fix: `ai_pipeline.eligible_matches()` now only admits fixtures kicking off within `AI_BATCH_KICKOFF_WINDOW_HOURS` (new config knob, default 48, documented in `.env.example`; read at call time so tests/deployments can tune it). Lineup/late-news evidence is only meaningful near kickoff and lineup refresh runs every 12h, so far-out fixtures would be re-billed again at their next cutoff regardless — billing drops from ~once per fixture per day to ~twice per fixture, with graded forecasts unchanged (grading takes the latest pre-kickoff snapshot). Batch tests moved to now-relative kickoffs (hardcoded 2026-12-30 dates would have broken the same way the lineup-refresh test already drifts); new test `test_ai_batch_ignores_fixtures_outside_kickoff_window` covers exclusion + window widening + no-rebill semantics. Known pre-existing failure (unrelated): `test_scheduler_lineup_refresh_job_end_to_end` — date-dependent drift.

- **Match details UX polish (2026-12-25)**: Completed. Match detail tab strip now scrolls with the mouse wheel (new `WheelScroller` client component wraps the tab nav; only intercepts the wheel when the strip actually overflows). Tightened the matchday hero and page header (smaller paddings, icon, and type sizes, desktop + mobile) so they take noticeably less vertical space.

- **Provider swap: Grok → OpenRouter (2026-12-28)**: Completed. New `ai_client.py` (`OpenRouterClient`) replaces deleted `ai_grok.py`: chat-completions (`/chat/completions`) with strict `response_format: json_schema` (12-key schema, `recommendation` enum), automatic single retry without the schema on HTTP 400 (models that reject structured output), fenced-JSON extraction fallback, `temperature 0`, `usage.include` for real cost capture (`usage.cost` recorded instead of the old hardcoded Grok price table, with a cheap-model fallback estimate). Exception classes renamed `Grok*Error` → `AI*Error`; rewired `ai_intelligence`, `ai_pipeline`, `app.py` (503/429/502 handlers), `cli.py` `ai-status` (now prints "OpenRouter API Usage"), scheduler docstring, README, `.env.example`/`.env`; `api_usage` provider is now `'openrouter'`; challenger label `ai_grok_assisted` → `ai_assisted`. Web copy de-Grok'd (AiAnalysisPanel, RequestAiAnalysis, api.ts/types.ts comments). Daily request cap raised 13 → 22 per user request; user's OpenRouter key set in `.env`. Tests renamed/rewritten for the new client (fake chat-completions shape, cost assertion); design doc amended (provider note at top). Suite: 67 passed, 1 skipped, 1 pre-existing failure (`test_scheduler_lineup_refresh_job_end_to_end`, date-drift, verified failing on the untouched tree).

- **ESPN evidence adapter (2026-12-28)**: Completed. New `espn.py` — free, keyless ESPN site-API adapter replacing SportMonks as the default evidence provider (`EVIDENCE_PROVIDER` config knob, default `espn`; `sportmonks` still selectable). Flow: per-league+date scoreboard requests (ESPN rejects hyphen date ranges, so the window is walked day by day, cached until window end) → events shaped by `_event_to_item` ("Home vs Away", epoch timestamp) → existing `resolve_schedule_matches` (kickoff ≤2h + normalized names, never guesses) → `build_evidence_item` merges summary rosters (lineups with starter/substitute flags) and the league injuries feed filtered to the two participating teams → cached per `fd_match_id` → `normalize_fixture` emits the shared evidence shape. `build_match_context` now resolves the provider from config via `importlib` (provider-neutral; `sportmonks_data` kwarg renamed `evidence_data`, module source labels provider-aware). Client sends a generic descriptive User-Agent (ESPN tarpits library-default UAs; observed ~29s responses) with a 60s timeout. Verified live: `run_lineup_refresh()` matched 9/32 upcoming fixtures (rest: CL/UNL uncovered by slug + name mismatches), cached, and `build_match_context` built a real Serie A context from the ESPN cache. Known limitation: ESPN's soccer injuries feed exists but is currently empty → injury module stays "unavailable" → NO PICK, identical to SportMonks-with-empty-sidelined behavior (the decision engine requires non-empty injury evidence). SofaScore (richer absence data) blocks non-browser access with 403 — not viable server-side. Also fixed `test_scheduler_lineup_refresh_job_end_to_end`'s date drift (hardcoded 2026-12-24 fixture vs real clock) by aligning the frozen `_utcnow` with a now-relative kickoff. Tests: 58 passed.

## Next Up
- Live OpenRouter validation on a real fixture (key is in `.env`); ESPN injuries feed is currently empty — re-check during a matchweek whether it populates.

## Open Questions
- Corner and player goalscorer markets: Corner models exist for club leagues (BL1, FL1, PD, PL, SA) using Poisson/NegBinomial; national and CL lack corner stats and remain marked unavailable. Player goalscorer markets remain disabled until verified player xG and starting lineups are systematically available.

## Architecture Decisions
- **AI Authority Gated**: Grok is an advisory contextual analysis service, never an unrestricted probability generator. All outputs must pass the deterministic decision engine.
- **Data Quality & Cutoff Protection**: Features and AI context strictly use data timestamped prior to kickoff (`cutoff < kickoff`).
- **Immutable Snapshots**: Predictions are snapshotted before kickoff and never mutated; grading strictly evaluates snapshots against verified match outcomes. AI decisions are recorded as NEW snapshot versions keyed to their `ai_analysis_id` (idempotent); grading automatically selects the latest pre-kickoff version.
- **Conservative Gating**: Incomplete evidence or model disagreement < 0.40 triggers NO PICK. Max AI probability adjustment is capped at 0.05.
- **Self-healing schema**: `db.connect()` applies idempotent AI-era `CREATE TABLE IF NOT EXISTS` migrations so any consumer (API, Streamlit, CLI) works on DBs predating the AI integration.

## Sessions Note
- 2026-12-21: Resolved 17-file merge conflict (took 2026-12-20 refresh side). Fixed `ai_analyses` missing-table crash in `/api/matches/{match_id}` by self-healing `connect()`. Tests: 56 passed, 1 skipped. Live Grok call blocked by xAI credits (HTTP 403) — user to top up.
