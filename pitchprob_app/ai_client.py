"""Secure OpenRouter client for structured match-analysis requests.

Replaces the former xAI Grok client (design section 10.1/10.2). Same contract:
compact structured context in, strict 12-key analysis JSON out, daily request
and monthly spend caps enforced against the `api_usage` table.
"""

from __future__ import annotations

import json
import hashlib
from datetime import datetime, timezone
from typing import Any

import requests

from config import (
    OPENROUTER_API_BASE_URL,
    OPENROUTER_API_KEY,
    OPENROUTER_DAILY_REQUEST_LIMIT,
    OPENROUTER_MODEL,
    OPENROUTER_MONTHLY_SPEND_LIMIT_USD,
    OPENROUTER_REQUEST_TIMEOUT_SECONDS,
)
from db import connect

REQUIRED_ANALYSIS_KEYS = (
    "match_id",
    "analysis_timestamp",
    "evidence_summary",
    "supporting_factors",
    "challenging_factors",
    "draw_observations",
    "missing_or_uncertain",
    "suggested_adjustment",
    "adjustment_explanation",
    "analysis_confidence",
    "source_references",
    "recommendation",
)

ANALYSIS_JSON_SCHEMA = {
    "name": "match_analysis",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "match_id": {"type": ["string", "number"]},
            "analysis_timestamp": {"type": "string"},
            "evidence_summary": {"type": "string"},
            "supporting_factors": {"type": "array", "items": {"type": "string"}},
            "challenging_factors": {"type": "array", "items": {"type": "string"}},
            "draw_observations": {"type": "string"},
            "missing_or_uncertain": {"type": "array", "items": {"type": "string"}},
            "suggested_adjustment": {
                "type": ["object", "null"],
                "properties": {
                    "H": {"type": "number"},
                    "D": {"type": "number"},
                    "A": {"type": "number"},
                },
                "required": ["H", "D", "A"],
                "additionalProperties": False,
            },
            "adjustment_explanation": {"type": "string"},
            "analysis_confidence": {"type": "string"},
            "source_references": {"type": "array", "items": {"type": "string"}},
            "recommendation": {
                "type": "string",
                "enum": ["retain", "review", "propose_adjustment"],
            },
        },
        "required": list(REQUIRED_ANALYSIS_KEYS),
        "additionalProperties": False,
    },
}

SYSTEM_PROMPT = (
    "You are a football match-analysis assistant. Use only the structured evidence "
    "supplied in the user payload. Never fabricate facts, sources, injuries, "
    "lineups, statistics, or events. If evidence is missing or uncertain, mark it "
    "uncertain and recommend retain or review. Return exactly one valid JSON object "
    "with keys: match_id, analysis_timestamp, evidence_summary, supporting_factors, "
    "challenging_factors, draw_observations, missing_or_uncertain, "
    "suggested_adjustment, adjustment_explanation, analysis_confidence, "
    "source_references, recommendation."
)


class AIConfigurationError(RuntimeError):
    pass


class AIUsageLimitError(RuntimeError):
    pass


class AIRequestError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _usage_limits() -> tuple[int, float]:
    with connect() as conn:
        now = _utc_now()
        day_prefix = now.strftime("%Y-%m-%d")
        month_prefix = now.strftime("%Y-%m")
        day_count = conn.execute(
            "SELECT COUNT(*) FROM api_usage WHERE provider = 'openrouter' AND substr(created_at, 1, 10) = ?",
            (day_prefix,),
        ).fetchone()[0]
        month_cost = conn.execute(
            "SELECT COALESCE(SUM(estimated_cost_usd), 0) FROM api_usage "
            "WHERE provider = 'openrouter' AND substr(created_at, 1, 7) = ?",
            (month_prefix,),
        ).fetchone()[0]
    return int(day_count), float(month_cost)


def _extract_json_text(raw: str) -> str:
    """Best-effort extraction of the JSON object from a model completion."""
    text = (raw or "").strip()
    if text.startswith("```"):
        # Drop a leading fenced-code marker (```json or ```) and a trailing fence.
        first_newline = text.find("\n")
        if first_newline != -1:
            text = text[first_newline + 1 :]
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        text = text[start : end + 1]
    return text.strip()


class OpenRouterClient:
    def __init__(
        self,
        *,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float | None = None,
        daily_limit: int | None = None,
        monthly_limit_usd: float | None = None,
        session: requests.Session | None = None,
    ) -> None:
        self.api_key = api_key if api_key is not None else OPENROUTER_API_KEY
        self.model = model or OPENROUTER_MODEL
        self.base_url = (base_url or OPENROUTER_API_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds or OPENROUTER_REQUEST_TIMEOUT_SECONDS
        self.daily_limit = (
            OPENROUTER_DAILY_REQUEST_LIMIT if daily_limit is None else daily_limit
        )
        self.monthly_limit_usd = (
            OPENROUTER_MONTHLY_SPEND_LIMIT_USD
            if monthly_limit_usd is None
            else monthly_limit_usd
        )
        self.session = session or requests.Session()
        self._cache: dict[str, dict[str, Any]] = {}

    def check_ready(self) -> None:
        if not self.api_key:
            raise AIConfigurationError(
                "OPENROUTER_API_KEY is not configured. Set it as a server-side environment secret."
            )

    def _record_usage(
        self,
        *,
        input_tokens: int,
        output_tokens: int,
        cached_input_tokens: int,
        cost_usd: float | None,
        success: bool,
        error_code: str | None = None,
    ) -> float:
        cached = max(0, cached_input_tokens)
        uncached = max(0, input_tokens - cached)
        if cost_usd is not None:
            estimated_cost = float(cost_usd)
        else:
            # Conservative fallback for models that omit usage.cost; ballparked
            # on small-flash-class pricing. OpenRouter normally reports `cost`.
            estimated_cost = (
                uncached * 0.5 / 1_000_000
                + cached * 0.125 / 1_000_000
                + output_tokens * 2.5 / 1_000_000
            )
        with connect() as conn:
            conn.execute(
                """INSERT INTO api_usage
                   (provider, endpoint, created_at, input_tokens, output_tokens,
                    cached_input_tokens, estimated_cost_usd, success, error_code)
                   VALUES ('openrouter', '/chat/completions', ?, ?, ?, ?, ?, ?, ?)""",
                (
                    _utc_now().isoformat(),
                    input_tokens,
                    output_tokens,
                    cached_input_tokens,
                    estimated_cost,
                    int(success),
                    error_code,
                ),
            )
        return estimated_cost

    def _build_payload(self, context: dict[str, Any], with_schema: bool) -> dict[str, Any]:
        canonical = json.dumps(
            context, sort_keys=True, separators=(",", ":"), ensure_ascii=True
        )
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": "Analyze this structured match context:\n" + canonical,
                },
            ],
            "temperature": 0,
            "usage": {"include": True},
        }
        if with_schema:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": ANALYSIS_JSON_SCHEMA,
            }
        return payload

    def analyze_match(self, context: dict[str, Any]) -> dict[str, Any]:
        """Send compact, structured match context and require a strict analysis JSON object."""
        self.check_ready()
        canonical = json.dumps(context, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        cache_key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if cache_key in self._cache:
            return dict(self._cache[cache_key])

        day_count, month_cost = _usage_limits()
        if day_count >= self.daily_limit:
            raise AIUsageLimitError(
                f"Daily AI request limit reached ({self.daily_limit})."
            )
        if month_cost >= self.monthly_limit_usd:
            raise AIUsageLimitError(
                f"Monthly AI spend limit reached (${self.monthly_limit_usd:.2f})."
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            # Generic app attribution; no personal data is sent.
            "X-Title": "PitchProb",
        }

        try:
            # Some OpenRouter models reject response_format; fall back to plain
            # prompting + local JSON extraction (the schema keys are validated
            # below either way).
            response = self.session.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json=self._build_payload(context, with_schema=True),
                timeout=self.timeout_seconds,
            )
            if response.status_code == 400:
                response = self.session.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=self._build_payload(context, with_schema=False),
                    timeout=self.timeout_seconds,
                )
        except requests.RequestException as err:
            self._record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                cost_usd=None,
                success=False,
                error_code=type(err).__name__,
            )
            raise AIRequestError("AI request failed before a response was received.") from err

        if response.status_code >= 400:
            self._record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                cost_usd=None,
                success=False,
                error_code=f"HTTP_{response.status_code}",
            )
            detail = ""
            try:
                body = response.json()
                detail = str(
                    (body.get("error") or {}).get("message") or body.get("message") or ""
                )[:300]
            except ValueError:
                pass
            raise AIRequestError(
                f"AI request failed with HTTP {response.status_code}."
                + (f" {detail}" if detail else "")
            )

        try:
            response_data = response.json()
        except ValueError as err:
            self._record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                cost_usd=None,
                success=False,
                error_code="INVALID_JSON",
            )
            raise AIRequestError("AI provider returned invalid JSON.") from err

        usage = response_data.get("usage") or {}
        input_tokens = int(usage.get("prompt_tokens") or 0)
        output_tokens = int(usage.get("completion_tokens") or 0)
        cached_input_tokens = int(
            (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        )
        raw_cost = usage.get("cost")
        cost_usd = float(raw_cost) if isinstance(raw_cost, (int, float)) else None

        text = ""
        choices = response_data.get("choices") or []
        if choices and isinstance(choices[0], dict):
            message = choices[0].get("message") or {}
            text = message.get("content") or ""

        try:
            result = json.loads(_extract_json_text(text))
        except (TypeError, json.JSONDecodeError) as err:
            self._record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                cost_usd=cost_usd,
                success=False,
                error_code="INVALID_ANALYSIS_JSON",
            )
            raise AIRequestError("AI response was not a valid analysis JSON object.") from err

        if not isinstance(result, dict):
            self._record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                cost_usd=cost_usd,
                success=False,
                error_code="INVALID_ANALYSIS_SHAPE",
            )
            raise AIRequestError("AI analysis JSON must be an object.")

        missing = sorted(set(REQUIRED_ANALYSIS_KEYS).difference(result))
        if missing:
            self._record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                cost_usd=cost_usd,
                success=False,
                error_code="INCOMPLETE_ANALYSIS_SCHEMA",
            )
            raise AIRequestError(
                f"AI analysis omitted required keys: {', '.join(missing)}."
            )

        if result["recommendation"] not in ("retain", "review", "propose_adjustment"):
            self._record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                cost_usd=cost_usd,
                success=False,
                error_code="INVALID_RECOMMENDATION",
            )
            raise AIRequestError("AI recommendation is not valid.")

        self._record_usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached_input_tokens,
            cost_usd=cost_usd,
            success=True,
        )
        self._cache[cache_key] = result
        return dict(result)
