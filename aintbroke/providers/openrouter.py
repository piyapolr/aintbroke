"""OpenRouter provider — credits + key info API."""

from __future__ import annotations

from datetime import datetime

import httpx

from aintbroke.config import get_api_key
from aintbroke.errors import format_http_error, format_request_error, not_configured
from aintbroke.models import CreditBalance, QuotaWindow, UsageData
from aintbroke.providers.base import Provider

OPENROUTER_BASE = "https://openrouter.ai/api/v1"


class OpenRouterProvider(Provider):
    name = "openrouter"

    def is_available(self) -> bool:
        return get_api_key(self.name) is not None

    async def fetch(self) -> UsageData:
        api_key = get_api_key(self.name)
        if not api_key:
            return UsageData(
                provider=self.name,
                error=not_configured(self.name),
                fetched_at=datetime.now(),
            )

        headers = {"Authorization": f"Bearer {api_key}"}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                credits_resp = await client.get(f"{OPENROUTER_BASE}/credits", headers=headers)
                credits_resp.raise_for_status()
                credits_data = credits_resp.json().get("data", {})

                key_resp = await client.get(f"{OPENROUTER_BASE}/key", headers=headers)
                key_resp.raise_for_status()
                key_data = key_resp.json().get("data", {})
        except httpx.HTTPStatusError as exc:
            return UsageData(
                provider=self.name,
                error=format_http_error(exc),
                fetched_at=datetime.now(),
            )
        except httpx.RequestError as exc:
            return UsageData(
                provider=self.name,
                error=format_request_error(exc),
                fetched_at=datetime.now(),
            )

        total_credits = float(credits_data.get("total_credits", 0))
        total_usage = float(credits_data.get("total_usage", 0))
        balance = total_credits - total_usage

        credits = CreditBalance(total=balance, currency="USD")

        spend = {
            "today": float(key_data.get("usage_daily", 0)),
            "7d": float(key_data.get("usage_weekly", 0)),
            "30d": float(key_data.get("usage_monthly", 0)),
        }

        windows: list[QuotaWindow] = []
        rate_limit = key_data.get("rate_limit")
        if rate_limit:
            limit = rate_limit.get("limit")
            remaining = rate_limit.get("remaining")
            if limit and remaining is not None:
                used_percent = max(0.0, min(100.0, (1 - remaining / limit) * 100))
                windows.append(
                    QuotaWindow(
                        label="Rate Limit",
                        used_percent=used_percent,
                        limit=f"{limit} req",
                    )
                )

        return UsageData(
            provider=self.name,
            identity=key_data.get("label"),
            credits=credits,
            spend=spend,
            windows=windows,
            fetched_at=datetime.now(),
        )
