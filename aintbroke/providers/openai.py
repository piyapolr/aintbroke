"""OpenAI provider — Admin API costs + per-model usage."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from aintbroke.config import get_api_key
from aintbroke.errors import format_http_error, format_request_error, not_configured
from aintbroke.models import CreditBalance, ModelUsage, UsageData
from aintbroke.providers.base import Provider

OPENAI_BASE = "https://api.openai.com/v1"


class OpenAIProvider(Provider):
    name = "openai"

    def is_available(self) -> bool:
        return get_api_key(self.name) is not None

    def _headers(self) -> dict[str, str]:
        api_key = get_api_key(self.name)
        return {"Authorization": f"Bearer {api_key}"}

    async def fetch(self) -> UsageData:
        api_key = get_api_key(self.name)
        if not api_key:
            return UsageData(
                provider=self.name,
                error=not_configured(self.name),
                fetched_at=datetime.now(timezone.utc),
            )

        now = datetime.now(timezone.utc)
        start_7d = int((now - timedelta(days=7)).timestamp())
        start_30d = int((now - timedelta(days=30)).timestamp())
        end = int(now.timestamp())

        spend: dict[str, float] = {}
        model_usage: list[ModelUsage] = []
        credits: CreditBalance | None = None
        error: str | None = None

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                headers = self._headers()

                # Organization costs (requires admin key)
                costs_resp = await client.get(
                    f"{OPENAI_BASE}/organization/costs",
                    headers=headers,
                    params={
                        "start_time": start_30d,
                        "end_time": end,
                        "bucket_width": "1d",
                    },
                )

                if costs_resp.status_code == 200:
                    costs_data = costs_resp.json()
                    total_7d = 0.0
                    total_30d = 0.0
                    for bucket in costs_data.get("data", []):
                        bucket_start = bucket.get("start_time", 0)
                        amount = sum(
                            float(r.get("amount", {}).get("value", 0))
                            for r in bucket.get("results", [])
                        )
                        total_30d += amount
                        if bucket_start >= start_7d:
                            total_7d += amount
                    spend = {"7d": total_7d, "30d": total_30d}
                elif costs_resp.status_code in (401, 403):
                    error = "Admin API access required — set OPENAI_ADMIN_KEY"
                else:
                    error = f"Costs API: HTTP {costs_resp.status_code}"

                # Per-model usage (completions)
                usage_resp = await client.get(
                    f"{OPENAI_BASE}/organization/usage/completions",
                    headers=headers,
                    params={
                        "start_time": start_7d,
                        "end_time": end,
                        "bucket_width": "1d",
                        "group_by": ["model"],
                    },
                )

                if usage_resp.status_code == 200:
                    usage_data = usage_resp.json()
                    model_tokens: dict[str, dict[str, int]] = {}
                    for bucket in usage_data.get("data", []):
                        for result in bucket.get("results", []):
                            model_id = result.get("model", "unknown")
                            if model_id not in model_tokens:
                                model_tokens[model_id] = {
                                    "input": 0,
                                    "output": 0,
                                    "cache_read": 0,
                                }
                            model_tokens[model_id]["input"] += result.get(
                                "input_tokens", 0
                            )
                            model_tokens[model_id]["output"] += result.get(
                                "output_tokens", 0
                            )
                            model_tokens[model_id]["cache_read"] += result.get(
                                "input_cached_tokens", 0
                            )

                    model_usage = [
                        ModelUsage(
                            model_id=mid,
                            provider=self.name,
                            input_tokens=tokens["input"],
                            output_tokens=tokens["output"],
                            cache_read_tokens=tokens["cache_read"],
                            total_tokens=tokens["input"] + tokens["output"],
                        )
                        for mid, tokens in sorted(
                            model_tokens.items(),
                            key=lambda x: x[1]["input"] + x[1]["output"],
                            reverse=True,
                        )
                    ]

                # Legacy credit balance fallback
                if not spend:
                    credit_resp = await client.get(
                        f"{OPENAI_BASE}/dashboard/billing/credit_grants",
                        headers=headers,
                    )
                    if credit_resp.status_code == 200:
                        grants = credit_resp.json().get("grants", {}).get("data", [])
                        total_remaining = sum(
                            float(g.get("remaining_balance", 0)) for g in grants
                        )
                        credits = CreditBalance(total=total_remaining, currency="USD")

        except httpx.HTTPStatusError as exc:
            return UsageData(
                provider=self.name,
                error=format_http_error(exc),
                fetched_at=datetime.now(timezone.utc),
            )
        except httpx.RequestError as exc:
            return UsageData(
                provider=self.name,
                error=format_request_error(exc),
                fetched_at=datetime.now(timezone.utc),
            )

        return UsageData(
            provider=self.name,
            credits=credits,
            spend=spend or None,
            model_usage=model_usage or None,
            error=error,
            fetched_at=datetime.now(),
        )
