"""Claude provider — OAuth + Admin API."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from aintbroke.config import get_api_key
from aintbroke.models import ModelUsage, QuotaWindow, UsageData
from aintbroke.providers.base import Provider
from aintbroke.utils import decode_jwt_claims, is_token_expired, read_json_file, unix_to_datetime

CLAUDE_CREDS_PATH = Path.home() / ".claude" / ".credentials.json"
ANTHROPIC_BASE = "https://api.anthropic.com"
OAUTH_USAGE_URL = f"{ANTHROPIC_BASE}/api/oauth/usage"


class ClaudeProvider(Provider):
    name = "claude"

    def is_available(self) -> bool:
        if get_api_key(self.name):
            return True
        creds = read_json_file(CLAUDE_CREDS_PATH)
        if not creds:
            return False
        oauth = creds.get("oauthAccount", creds)
        return bool(oauth.get("accessToken") or oauth.get("access_token"))

    def _oauth_token(self) -> str | None:
        creds = read_json_file(CLAUDE_CREDS_PATH)
        if not creds:
            return None
        oauth = creds.get("oauthAccount", creds)
        return oauth.get("accessToken") or oauth.get("access_token")

    async def _fetch_oauth_usage(self, token: str) -> UsageData:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                OAUTH_USAGE_URL,
                headers={
                    "Authorization": f"Bearer {token}",
                    "anthropic-beta": "oauth-2025-04-20",
                },
            )
            response.raise_for_status()
            data = response.json()

        windows: list[QuotaWindow] = []
        window_map = {
            "five_hour": "Session",
            "seven_day": "Weekly",
            "seven_day_sonnet": "Sonnet Weekly",
            "seven_day_opus": "Opus Weekly",
        }

        for key, label in window_map.items():
            window = data.get(key)
            if not window:
                continue
            utilization = window.get("utilization") or window.get("used_percent")
            if utilization is None:
                continue
            used_percent = float(utilization) * 100 if utilization <= 1 else float(utilization)
            reset_at = None
            if window.get("resets_at"):
                reset_at = unix_to_datetime(window["resets_at"])
            elif window.get("reset_at"):
                reset_at = unix_to_datetime(window["reset_at"])
            windows.append(
                QuotaWindow(label=label, used_percent=used_percent, reset_at=reset_at)
            )

        claims = decode_jwt_claims(token)
        plan = data.get("subscriptionType") or data.get("rate_limit_tier")

        return UsageData(
            provider=self.name,
            identity=claims.get("email"),
            plan=plan,
            windows=windows,
            fetched_at=datetime.now(timezone.utc),
        )

    async def _fetch_admin_usage(self, api_key: str) -> UsageData:
        now = datetime.now(timezone.utc)
        start_30d = int((now - timedelta(days=30)).timestamp())
        start_7d = int((now - timedelta(days=7)).timestamp())
        end = int(now.timestamp())

        spend: dict[str, float] = {}
        model_usage: list[ModelUsage] = []

        async with httpx.AsyncClient(timeout=15.0) as client:
            headers = {
                "x-api-key": api_key,
                "anthropic-version": "2023-06-01",
            }

            cost_resp = await client.get(
                f"{ANTHROPIC_BASE}/v1/organizations/cost_report",
                headers=headers,
                params={"starting_at": start_30d, "ending_at": end, "bucket_width": "1d"},
            )
            if cost_resp.status_code == 200:
                cost_data = cost_resp.json()
                total_7d = 0.0
                total_30d = 0.0
                for bucket in cost_data.get("data", []):
                    bucket_start = bucket.get("starting_at", 0)
                    amount = sum(float(r.get("amount", 0)) for r in bucket.get("results", []))
                    total_30d += amount
                    if bucket_start >= start_7d:
                        total_7d += amount
                spend = {"7d": total_7d, "30d": total_30d}

            usage_resp = await client.get(
                f"{ANTHROPIC_BASE}/v1/organizations/usage_report/messages",
                headers=headers,
                params={
                    "starting_at": start_7d,
                    "ending_at": end,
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
                                "cache_write": 0,
                            }
                        model_tokens[model_id]["input"] += result.get("input_tokens", 0)
                        model_tokens[model_id]["output"] += result.get("output_tokens", 0)
                        model_tokens[model_id]["cache_read"] += result.get(
                            "cache_read_input_tokens", 0
                        )
                        model_tokens[model_id]["cache_write"] += result.get(
                            "cache_creation_input_tokens", 0
                        )

                model_usage = [
                    ModelUsage(
                        model_id=mid,
                        provider=self.name,
                        input_tokens=t["input"],
                        output_tokens=t["output"],
                        cache_read_tokens=t["cache_read"],
                        cache_write_tokens=t["cache_write"],
                        total_tokens=t["input"] + t["output"],
                    )
                    for mid, t in sorted(
                        model_tokens.items(),
                        key=lambda x: x[1]["input"] + x[1]["output"],
                        reverse=True,
                    )
                ]

        return UsageData(
            provider=self.name,
            spend=spend or None,
            model_usage=model_usage or None,
            fetched_at=datetime.now(timezone.utc),
        )

    async def fetch(self) -> UsageData:
        admin_key = get_api_key(self.name)
        oauth_token = self._oauth_token()

        if not admin_key and not oauth_token:
            return UsageData(
                provider=self.name,
                error="Not configured — set ANTHROPIC_ADMIN_KEY or run `claude` to authenticate",
                fetched_at=datetime.now(timezone.utc),
            )

        usage_data: UsageData | None = None
        admin_data: UsageData | None = None

        if oauth_token:
            if is_token_expired(oauth_token):
                return UsageData(
                    provider=self.name,
                    error="OAuth token expired — run `claude` to re-authenticate",
                    fetched_at=datetime.now(timezone.utc),
                )
            try:
                usage_data = await self._fetch_oauth_usage(oauth_token)
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code == 401:
                    return UsageData(
                        provider=self.name,
                        error="OAuth token expired — run `claude` to re-authenticate",
                        fetched_at=datetime.now(timezone.utc),
                    )
                usage_data = UsageData(
                    provider=self.name,
                    error=f"OAuth API: HTTP {exc.response.status_code}",
                    fetched_at=datetime.now(timezone.utc),
                )
            except httpx.RequestError as exc:
                usage_data = UsageData(
                    provider=self.name,
                    error=f"OAuth request failed: {exc}",
                    fetched_at=datetime.now(timezone.utc),
                )

        if admin_key:
            try:
                admin_data = await self._fetch_admin_usage(admin_key)
            except httpx.HTTPStatusError as exc:
                if not usage_data:
                    return UsageData(
                        provider=self.name,
                        error=f"Admin API: HTTP {exc.response.status_code}",
                        fetched_at=datetime.now(timezone.utc),
                    )
            except httpx.RequestError as exc:
                if not usage_data:
                    return UsageData(
                        provider=self.name,
                        error=f"Admin request failed: {exc}",
                        fetched_at=datetime.now(timezone.utc),
                    )

        if usage_data and admin_data:
            return UsageData(
                provider=self.name,
                identity=usage_data.identity,
                plan=usage_data.plan,
                windows=usage_data.windows,
                spend=admin_data.spend,
                model_usage=admin_data.model_usage,
                fetched_at=datetime.now(timezone.utc),
            )

        return usage_data or admin_data or UsageData(
            provider=self.name,
            error="Failed to fetch usage",
            fetched_at=datetime.now(timezone.utc),
        )
