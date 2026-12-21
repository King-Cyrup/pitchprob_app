"""Secure xAI Grok client for structured match-analysis requests."""

from __future__ import annotations

import json
import hashlib
import time
from datetime import datetime, timezone
from typing import Any

import requests

from config import (
    XAI_API_BASE_URL,
    XAI_API_KEY,
    XAI_DAILY_REQUEST_LIMIT,
    XAI_MONTHLY_SPEND_LIMIT_USD,
    XAI_MODEL,
    XAI_REQUEST_TIMEOUT_SECONDS,
)
from db import connect


class GrokConfigurationError(RuntimeError):
    pass


class GrokUsageLimitError(RuntimeError):
    pass


class GrokRequestError(RuntimeError):
    pass


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _usage_limits() -> tuple[int, float]:
    with connect() as conn:
        now = _utc_now()
        day_prefix = now.strftime("%Y-%m-%d")
        month_prefix = now.strftime("%Y-%m")
        day_count = conn.execute(
            "SELECT COUNT(*) FROM api_usage WHERE provider = 'xai' AND substr(created_at, 1, 10) = ?",
            (day_prefix,),
        ).fetchone()[0]
        month_cost = conn.execute(
            "SELECT COALESCE(SUM(estimated_cost_usd), 0) FROM api_usage "
            "WHERE provider = 'xai' AND substr(created_at, 1, 7) = ?",
            (month_prefix,),
        ).fetchone()[0]
    return int(day_count), float(month_cost)


def _record_usage(
    *,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int,
    success: bool,
    error_code: str | None = None,
) -> float:
    cached = max(0, cached_input_tokens)
    uncached = max(0, input_tokens - cached)
    estimated_cost = (
        uncached * 2.0 / 1_000_000
        + cached * 0.50 / 1_000_000
        + output_tokens * 6.0 / 1_000_000
    )
    with connect() as conn:
        conn.execute(
            """INSERT INTO api_usage
               (provider, endpoint, created_at, input_tokens, output_tokens,
                cached_input_tokens, estimated_cost_usd, success, error_code)
               VALUES ('xai', '/v1/responses', ?, ?, ?, ?, ?, ?, ?)""",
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


class GrokClient:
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
        self.api_key = api_key if api_key is not None else XAI_API_KEY
        self.model = model or XAI_MODEL
        self.base_url = (base_url or XAI_API_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds or XAI_REQUEST_TIMEOUT_SECONDS
        self.daily_limit = XAI_DAILY_REQUEST_LIMIT if daily_limit is None else daily_limit
        self.monthly_limit_usd = (
            XAI_MONTHLY_SPEND_LIMIT_USD
            if monthly_limit_usd is None
            else monthly_limit_usd
        )
        self.session = session or requests.Session()
        self._cache: dict[str, dict[str, Any]] = {}

    def check_ready(self) -> None:
        if not self.api_key:
            raise GrokConfigurationError(
                "XAI_API_KEY is not configured. Set it as a server-side environment secret."
            )

    def analyze_match(self, context: dict[str, Any]) -> dict[str, Any]:
        """Send compact, structured match context and require a strict analysis JSON object."""
        self.check_ready()
        canonical = json.dumps(context, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        cache_key = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if cache_key in self._cache:
            return dict(self._cache[cache_key])

        day_count, month_cost = _usage_limits()
        if day_count >= self.daily_limit:
            raise GrokUsageLimitError(
                f"Daily Grok request limit reached ({self.daily_limit})."
            )
        if month_cost >= self.monthly_limit_usd:
            raise GrokUsageLimitError(
                f"Monthly Grok spend limit reached (${self.monthly_limit_usd:.2f})."
            )

        system_prompt = (
            "You are a football match-analysis assistant. Use only the structured evidence "
            "supplied in the user payload. Never fabricate facts, sources, injuries, "
            "lineups, statistics, or events. If evidence is missing or uncertain, mark it "
            "uncertain and recommend retain or review. Return exactly one valid JSON object "
            "with keys: match_id, analysis_timestamp, evidence_summary, supporting_factors, "
            "challenging_factors, draw_observations, missing_or_uncertain, "
            "suggested_adjustment, adjustment_explanation, analysis_confidence, "
            "source_references, recommendation."
        )
        payload = {
            "model": self.model,
            "input": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": "Analyze this structured match context:\n"
                    + canonical,
                },
            ],
            "store": False,
            "temperature": 0,
        }

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        try:
            response = self.session.post(
                f"{self.base_url}/responses",
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as err:
            _record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                success=False,
                error_code=type(err).__name__,
            )
            raise GrokRequestError("Grok request failed before a response was received.") from err

        if response.status_code >= 400:
            _record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                success=False,
                error_code=f"HTTP_{response.status_code}",
            )
            raise GrokRequestError(
                f"Grok request failed with HTTP {response.status_code}."
            )

        try:
            response_data = response.json()
        except ValueError as err:
            _record_usage(
                input_tokens=0,
                output_tokens=0,
                cached_input_tokens=0,
                success=False,
                error_code="INVALID_JSON",
            )
            raise GrokRequestError("Grok returned invalid JSON.") from err

        usage = response_data.get("usage") or {}
        input_tokens = int(usage.get("input_tokens") or 0)
        output_tokens = int(usage.get("output_tokens") or 0)
        cached_input_tokens = int(
            (usage.get("input_tokens_details") or {}).get("cached_tokens") or 0
        )

        text = response_data.get("output_text")
        if not text:
            text_parts = []
            for item in response_data.get("output") or []:
                for content in item.get("content") or []:
                    if content.get("type") in ("output_text", "text"):
                        text_parts.append(content.get("text") or "")
            text = "\n".join(text_parts)

        try:
            result = json.loads(text)
        except (TypeError, json.JSONDecodeError) as err:
            _record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                success=False,
                error_code="INVALID_ANALYSIS_JSON",
            )
            raise GrokRequestError("Grok response was not a valid analysis JSON object.") from err

        if not isinstance(result, dict):
            _record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                success=False,
                error_code="INVALID_ANALYSIS_SHAPE",
            )
            raise GrokRequestError("Grok analysis JSON must be an object.")

        required = {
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
        }
        missing = sorted(required.difference(result))
        if missing:
            _record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                success=False,
                error_code="INCOMPLETE_ANALYSIS_SCHEMA",
            )
            raise GrokRequestError(
                f"Grok analysis omitted required keys: {', '.join(missing)}."
            )

        if result["recommendation"] not in ("retain", "review", "propose_adjustment"):
            _record_usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cached_input_tokens=cached_input_tokens,
                success=False,
                error_code="INVALID_RECOMMENDATION",
            )
            raise GrokRequestError("Grok recommendation is not valid.")

        _record_usage(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached_input_tokens,
            success=True,
        )
        self._cache[cache_key] = result
        return dict(result)
