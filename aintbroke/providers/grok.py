"""Grok provider — auth.json + billing JSON-RPC."""

from __future__ import annotations

import asyncio
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import httpx

from aintbroke.config import get_api_key
from aintbroke.errors import format_http_error, format_request_error, not_configured
from aintbroke.models import QuotaWindow, UsageData
from aintbroke.providers.base import Provider
from aintbroke.utils import decode_jwt_claims, read_json_file

GROK_AUTH_PATH = Path.home() / ".grok" / "auth.json"
XAI_API_URL = "https://api.x.ai/v1/api-key"


class GrokProvider(Provider):
    name = "grok"

    def is_available(self) -> bool:
        if get_api_key(self.name):
            return True
        return GROK_AUTH_PATH.exists()

    def _load_oauth_entry(self) -> dict | None:
        data = read_json_file(GROK_AUTH_PATH)
        if not data:
            return None
        for key, entry in data.items():
            if "auth.x.ai" in key and isinstance(entry, dict):
                return entry
        for entry in data.values():
            if isinstance(entry, dict) and entry.get("key"):
                return entry
        return None

    async def _fetch_api_key_info(self, api_key: str) -> UsageData:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                XAI_API_URL,
                headers={"Authorization": f"Bearer {api_key}"},
            )
            response.raise_for_status()
            data = response.json()

        return UsageData(
            provider=self.name,
            identity=data.get("name") or data.get("team_id"),
            plan=data.get("acl") or "API Key",
            fetched_at=datetime.now(timezone.utc),
        )

    async def _fetch_billing_rpc(self) -> dict | None:
        grok_bin = shutil.which("grok") or str(Path.home() / ".grok" / "bin" / "grok")
        if not Path(grok_bin).exists():
            return None

        try:
            proc = await asyncio.create_subprocess_exec(
                grok_bin,
                "agent",
                "stdio",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError:
            return None

        init_msg = json.dumps(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "1",
                    "clientCapabilities": {
                        "fs": {"readTextFile": False, "writeTextFile": False},
                        "terminal": False,
                    },
                },
            }
        )
        billing_msg = json.dumps(
            {"jsonrpc": "2.0", "id": 2, "method": "x.ai/billing", "params": {}}
        ).replace("\\/", "/")

        assert proc.stdin is not None
        proc.stdin.write((init_msg + "\n").encode())
        proc.stdin.write((billing_msg + "\n").encode())
        await proc.stdin.drain()

        results: list[dict] = []
        assert proc.stdout is not None
        try:
            for _ in range(5):
                try:
                    line = await asyncio.wait_for(proc.stdout.readline(), timeout=8.0)
                except (TimeoutError, asyncio.TimeoutError):
                    break
                if not line:
                    break
                try:
                    results.append(json.loads(line.decode()))
                except json.JSONDecodeError:
                    continue
        except (TimeoutError, asyncio.TimeoutError):
            pass
        finally:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=3.0)
            except (TimeoutError, asyncio.TimeoutError):
                proc.kill()

        for result in results:
            if result.get("id") == 2 and "result" in result:
                return result["result"]
        return None

    def _parse_billing(self, billing: dict, entry: dict | None) -> UsageData:
        windows: list[QuotaWindow] = []
        monthly_limit = (billing.get("monthlyLimit") or {}).get("val", 0)
        total_used = (billing.get("usage", {}).get("totalUsed") or {}).get("val", 0)
        if monthly_limit > 0:
            used_percent = min(100.0, (total_used / monthly_limit) * 100)
            reset_at = None
            cycle = billing.get("billingCycle", {})
            end_str = cycle.get("billingPeriodEnd")
            if end_str:
                try:
                    reset_at = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
                except ValueError:
                    pass
            windows.append(
                QuotaWindow(label="Monthly", used_percent=used_percent, reset_at=reset_at)
            )

        identity = entry.get("email") if entry else None
        plan = None
        if entry:
            plan = "SuperGrok" if entry.get("auth_mode") == "oidc" else entry.get("auth_mode")

        return UsageData(
            provider=self.name,
            identity=identity,
            plan=plan,
            windows=windows,
            fetched_at=datetime.now(timezone.utc),
        )

    async def fetch(self) -> UsageData:
        api_key = get_api_key(self.name)
        if api_key:
            try:
                return await self._fetch_api_key_info(api_key)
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

        entry = self._load_oauth_entry()
        if not entry:
            return UsageData(
                provider=self.name,
                error=not_configured(self.name),
                fetched_at=datetime.now(timezone.utc),
            )

        expires_at = entry.get("expires_at")
        if expires_at:
            try:
                expiry = datetime.fromisoformat(expires_at.replace("Z", "+00:00"))
                if expiry < datetime.now(timezone.utc):
                    return UsageData(
                        provider=self.name,
                        identity=entry.get("email"),
                        error="Token expired — run `grok login` to re-authenticate",
                        fetched_at=datetime.now(timezone.utc),
                    )
            except ValueError:
                pass

        billing = await self._fetch_billing_rpc()
        if billing:
            return self._parse_billing(billing, entry)

        # Identity-only fallback when billing RPC unavailable
        claims = decode_jwt_claims(entry.get("key"))
        return UsageData(
            provider=self.name,
            identity=entry.get("email") or claims.get("email"),
            plan="SuperGrok" if entry.get("auth_mode") == "oidc" else entry.get("auth_mode"),
            error=None,
            fetched_at=datetime.now(timezone.utc),
        )
