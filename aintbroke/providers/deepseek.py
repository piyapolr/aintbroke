"""DeepSeek provider — balance API."""

from __future__ import annotations

from datetime import datetime

import httpx

from aintbroke.config import get_api_key
from aintbroke.errors import format_http_error, format_request_error, not_configured
from aintbroke.models import CreditBalance, UsageData
from aintbroke.providers.base import Provider

DEEPSEEK_BALANCE_URL = "https://api.deepseek.com/user/balance"


class DeepSeekProvider(Provider):
    name = "deepseek"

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

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    DEEPSEEK_BALANCE_URL,
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                response.raise_for_status()
                data = response.json()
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

        balance_info = data.get("balance_infos", [{}])[0]
        currency = balance_info.get("currency", "USD")
        total = float(balance_info.get("total_balance", 0))
        granted = float(balance_info.get("granted_balance", 0)) or None
        paid = float(balance_info.get("topped_up_balance", 0)) or None

        credits = CreditBalance(
            total=total,
            granted=granted,
            paid=paid,
            currency=currency,
        )

        return UsageData(
            provider=self.name,
            credits=credits,
            fetched_at=datetime.now(),
        )
