"""90-day historical backfill for providers with history APIs."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone

import httpx

from aintbroke.config import get_api_key
from aintbroke.db import get_connection, save_model_usage_daily
from aintbroke.models import ModelUsage
from aintbroke.pricing import compute_cost
from aintbroke.providers.opencode import OPENCODE_DB_PATH, _parse_model_id, _parse_provider_id

ANTHROPIC_BASE = "https://api.anthropic.com"
OPENAI_BASE = "https://api.openai.com/v1"

BACKFILL_PROVIDERS = {"openai", "claude", "opencode"}


def is_backfill_done(provider: str) -> bool:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT completed_at FROM backfill_state WHERE provider = ?",
            (provider,),
        ).fetchone()
        return row is not None
    finally:
        conn.close()


def mark_backfill_done(provider: str) -> None:
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO backfill_state (provider, completed_at)
            VALUES (?, ?)
            ON CONFLICT(provider) DO UPDATE SET completed_at = excluded.completed_at
            """,
            (provider, datetime.now(timezone.utc).isoformat()),
        )
        conn.commit()
    finally:
        conn.close()


async def backfill_openai(days: int = 90) -> int:
    """Backfill OpenAI daily costs and per-model usage."""
    api_key = get_api_key("openai")
    if not api_key:
        return 0

    now = datetime.now(timezone.utc)
    start = int((now - timedelta(days=days)).timestamp())
    end = int(now.timestamp())
    records = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        headers = {"Authorization": f"Bearer {api_key}"}

        usage_resp = await client.get(
            f"{OPENAI_BASE}/organization/usage/completions",
            headers=headers,
            params={
                "start_time": start,
                "end_time": end,
                "bucket_width": "1d",
                "group_by": ["model"],
            },
        )
        if usage_resp.status_code != 200:
            return 0

        daily_models: dict[date, dict[str, dict]] = defaultdict(
            lambda: defaultdict(
                lambda: {
                    "input": 0,
                    "output": 0,
                    "cache_read": 0,
                    "provider": "openai",
                }
            )
        )

        for bucket in usage_resp.json().get("data", []):
            bucket_start = bucket.get("start_time", 0)
            bucket_date = datetime.fromtimestamp(bucket_start, tz=timezone.utc).date()
            for result in bucket.get("results", []):
                model_id = result.get("model", "unknown")
                daily_models[bucket_date][model_id]["input"] += result.get("input_tokens", 0)
                daily_models[bucket_date][model_id]["output"] += result.get("output_tokens", 0)
                daily_models[bucket_date][model_id]["cache_read"] += result.get(
                    "input_cached_tokens", 0
                )

        for bucket_date, models in daily_models.items():
            model_usage = [
                ModelUsage(
                    model_id=mid,
                    provider=info["provider"],
                    input_tokens=info["input"],
                    output_tokens=info["output"],
                    cache_read_tokens=info["cache_read"],
                    total_tokens=info["input"] + info["output"],
                    computed_cost_usd=compute_cost(
                        mid,
                        "openai",
                        info["input"],
                        info["output"],
                        info["cache_read"],
                    ),
                )
                for mid, info in models.items()
            ]
            save_model_usage_daily(bucket_date, "openai", model_usage)
            records += len(model_usage)

    mark_backfill_done("openai")
    return records


async def backfill_claude(days: int = 90) -> int:
    """Backfill Claude Admin API daily usage."""
    api_key = get_api_key("claude")
    if not api_key:
        return 0

    now = datetime.now(timezone.utc)
    start = int((now - timedelta(days=days)).timestamp())
    end = int(now.timestamp())
    records = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        resp = await client.get(
            f"{ANTHROPIC_BASE}/v1/organizations/usage_report/messages",
            headers=headers,
            params={
                "starting_at": start,
                "ending_at": end,
                "bucket_width": "1d",
                "group_by": ["model"],
            },
        )
        if resp.status_code != 200:
            return 0

        daily_models: dict[date, dict[str, dict]] = defaultdict(
            lambda: defaultdict(
                lambda: {
                    "input": 0,
                    "output": 0,
                    "cache_read": 0,
                    "cache_write": 0,
                    "provider": "claude",
                }
            )
        )

        for bucket in resp.json().get("data", []):
            bucket_start = bucket.get("starting_at", 0)
            bucket_date = datetime.fromtimestamp(bucket_start, tz=timezone.utc).date()
            for result in bucket.get("results", []):
                model_id = result.get("model", "unknown")
                m = daily_models[bucket_date][model_id]
                m["input"] += result.get("input_tokens", 0)
                m["output"] += result.get("output_tokens", 0)
                m["cache_read"] += result.get("cache_read_input_tokens", 0)
                m["cache_write"] += result.get("cache_creation_input_tokens", 0)

        for bucket_date, models in daily_models.items():
            model_usage = [
                ModelUsage(
                    model_id=mid,
                    provider=info["provider"],
                    input_tokens=info["input"],
                    output_tokens=info["output"],
                    cache_read_tokens=info["cache_read"],
                    cache_write_tokens=info["cache_write"],
                    total_tokens=info["input"] + info["output"],
                    computed_cost_usd=compute_cost(
                        mid,
                        "claude",
                        info["input"],
                        info["output"],
                        info["cache_read"],
                        info["cache_write"],
                    ),
                )
                for mid, info in models.items()
            ]
            save_model_usage_daily(bucket_date, "claude", model_usage)
            records += len(model_usage)

    mark_backfill_done("claude")
    return records


def backfill_opencode(days: int = 90) -> int:
    """Backfill OpenCode daily usage from local session DB."""
    if not OPENCODE_DB_PATH.exists():
        return 0

    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    cutoff_ms = int(cutoff.timestamp() * 1000)
    records = 0

    conn = sqlite3.connect(OPENCODE_DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT model, cost, tokens_input, tokens_output,
                   tokens_reasoning, tokens_cache_read, tokens_cache_write,
                   time_created
            FROM session
            WHERE time_created >= ?
            """,
            (cutoff_ms,),
        ).fetchall()
    finally:
        conn.close()

    daily_models: dict[date, dict[str, dict]] = defaultdict(
        lambda: defaultdict(
            lambda: {
                "input": 0,
                "output": 0,
                "cache_read": 0,
                "cache_write": 0,
                "reasoning": 0,
                "cost": 0.0,
                "provider": "opencode",
            }
        )
    )

    for row in rows:
        ts = row["time_created"]
        if not ts:
            continue
        bucket_date = datetime.fromtimestamp(ts / 1000, tz=timezone.utc).date()
        model_id = _parse_model_id(row["model"])
        provider_id = _parse_provider_id(row["model"])
        info = daily_models[bucket_date][model_id]
        info["input"] += int(row["tokens_input"] or 0)
        info["output"] += int(row["tokens_output"] or 0)
        info["cache_read"] += int(row["tokens_cache_read"] or 0)
        info["cache_write"] += int(row["tokens_cache_write"] or 0)
        info["reasoning"] += int(row["tokens_reasoning"] or 0)
        info["cost"] += float(row["cost"] or 0)
        info["provider"] = provider_id

    for bucket_date, models in daily_models.items():
        model_usage = [
            ModelUsage(
                model_id=mid,
                provider=info["provider"],
                input_tokens=info["input"],
                output_tokens=info["output"],
                cache_read_tokens=info["cache_read"],
                cache_write_tokens=info["cache_write"],
                reasoning_tokens=info["reasoning"],
                total_tokens=info["input"] + info["output"],
                cost_usd=info["cost"] if info["cost"] > 0 else None,
            )
            for mid, info in models.items()
        ]
        save_model_usage_daily(bucket_date, "opencode", model_usage)
        records += len(model_usage)

    mark_backfill_done("opencode")
    return records


async def run_backfill_if_needed(days: int = 90) -> dict[str, int]:
    """Run backfill for providers that haven't been backfilled yet."""
    results: dict[str, int] = {}

    if not is_backfill_done("openai") and get_api_key("openai"):
        results["openai"] = await backfill_openai(days)

    if not is_backfill_done("claude") and get_api_key("claude"):
        results["claude"] = await backfill_claude(days)

    if not is_backfill_done("opencode") and OPENCODE_DB_PATH.exists():
        results["opencode"] = backfill_opencode(days)

    return results
