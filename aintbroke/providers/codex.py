"""Codex provider — OAuth + JSON-RPC / wham usage API."""

from __future__ import annotations

import asyncio
import json
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx

from aintbroke.errors import format_http_error, format_request_error, not_configured
from aintbroke.models import CreditBalance, QuotaWindow, UsageData
from aintbroke.providers.base import Provider
from aintbroke.utils import decode_jwt_claims, read_json_file, unix_to_datetime

CODEX_AUTH_PATH = Path.home() / ".codex" / "auth.json"
WHAM_USAGE_URL = "https://chatgpt.com/backend-api/wham/usage"


class CodexProvider(Provider):
    name = "codex"

    def is_available(self) -> bool:
        return CODEX_AUTH_PATH.exists()

    def _load_auth(self) -> dict | None:
        return read_json_file(CODEX_AUTH_PATH)

    def _access_token(self) -> str | None:
        auth = self._load_auth()
        if not auth:
            return None
        tokens = auth.get("tokens", {})
        if isinstance(tokens, dict):
            return tokens.get("access_token")
        return None

    async def _fetch_via_rpc(self) -> UsageData | None:
        codex_bin = shutil.which("codex")
        if not codex_bin:
            return None

        try:
            proc = await asyncio.create_subprocess_exec(
                codex_bin,
                "-s",
                "read-only",
                "-a",
                "untrusted",
                "app-server",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError:
            return None

        async def send_rpc(method: str, params: dict | None = None, req_id: int = 1) -> dict | None:
            msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
            if params is not None:
                msg["params"] = params
            assert proc.stdin is not None
            proc.stdin.write((json.dumps(msg) + "\n").encode())
            await proc.stdin.drain()
            assert proc.stdout is not None
            try:
                line = await asyncio.wait_for(proc.stdout.readline(), timeout=8.0)
            except (TimeoutError, asyncio.TimeoutError):
                return None
            if not line:
                return None
            try:
                return json.loads(line.decode())
            except json.JSONDecodeError:
                return None

        try:
            await send_rpc(
                "initialize",
                {"clientInfo": {"name": "aintbroke", "version": "0.1.0"}},
                req_id=1,
            )
            limits_resp = await send_rpc("account/rateLimits/read", req_id=2)
            account_resp = await send_rpc("account/read", req_id=3)
        finally:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), timeout=3.0)
            except (TimeoutError, asyncio.TimeoutError):
                proc.kill()

        if not limits_resp or "result" not in limits_resp:
            return None

        result = limits_resp["result"]
        windows: list[QuotaWindow] = []
        for label, key in [("Session", "primary"), ("Weekly", "secondary")]:
            window = result.get(key) or result.get(f"{key}Window") or result.get(f"{key}_window")
            if not window:
                continue
            used = float(window.get("usedPercent", window.get("used_percent", 0)))
            reset_at = unix_to_datetime(window.get("resetAt", window.get("reset_at")))
            windows.append(QuotaWindow(label=label, used_percent=used, reset_at=reset_at))

        credits: CreditBalance | None = None
        credits_data = result.get("credits") or {}
        if credits_data:
            balance = credits_data.get("balance")
            if balance is not None:
                credits = CreditBalance(total=float(balance), currency="USD")

        identity = None
        plan = None
        if account_resp and "result" in account_resp:
            acct = account_resp["result"]
            identity = acct.get("email")
            plan = acct.get("planType") or acct.get("plan_type")

        return UsageData(
            provider=self.name,
            identity=identity,
            plan=plan,
            windows=windows,
            credits=credits,
            fetched_at=datetime.now(timezone.utc),
        )

    async def _fetch_via_wham(self, token: str) -> UsageData:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.get(
                WHAM_USAGE_URL,
                headers={"Authorization": f"Bearer {token}"},
            )
            response.raise_for_status()
            data = response.json()

        windows: list[QuotaWindow] = []
        rate_limit = data.get("rate_limit", {})
        for label, key in [("Session", "primary_window"), ("Weekly", "secondary_window")]:
            window = rate_limit.get(key, {})
            if not window:
                continue
            used = float(window.get("used_percent", 0))
            reset_at = unix_to_datetime(window.get("reset_at"))
            if reset_at is None:
                reset_secs = window.get("reset_after_seconds")
                if reset_secs:
                    reset_at = datetime.now(timezone.utc) + timedelta(seconds=float(reset_secs))
            windows.append(QuotaWindow(label=label, used_percent=used, reset_at=reset_at))

        credits: CreditBalance | None = None
        credits_data = data.get("credits", {})
        if credits_data and credits_data.get("balance") is not None:
            credits = CreditBalance(total=float(credits_data["balance"]), currency="USD")

        claims = decode_jwt_claims(token)
        return UsageData(
            provider=self.name,
            identity=data.get("email") or claims.get("email"),
            plan=data.get("plan_type"),
            windows=windows,
            credits=credits,
            fetched_at=datetime.now(timezone.utc),
        )

    async def fetch(self) -> UsageData:
        token = self._access_token()
        if not token:
            return UsageData(
                provider=self.name,
                error=not_configured(self.name),
                fetched_at=datetime.now(timezone.utc),
            )

        # Try JSON-RPC first, fall back to wham/usage API
        try:
            rpc_data = await self._fetch_via_rpc()
            if rpc_data and (rpc_data.windows or rpc_data.credits):
                return rpc_data
        except Exception:
            pass

        try:
            return await self._fetch_via_wham(token)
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
