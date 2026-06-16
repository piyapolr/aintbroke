"""Gemini provider — CLI OAuth + quota API."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import httpx

from aintbroke.models import QuotaWindow, UsageData
from aintbroke.providers.base import Provider
from aintbroke.utils import (
    GOOGLE_TOKEN_URL,
    decode_jwt_claims,
    find_gemini_oauth_credentials,
    read_json_file,
    refresh_oauth_token,
    write_json_file,
)

GEMINI_CREDS_PATH = Path.home() / ".gemini" / "oauth_creds.json"
GEMINI_SETTINGS_PATH = Path.home() / ".gemini" / "settings.json"
QUOTA_URL = "https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota"
LOAD_CODE_ASSIST_URL = "https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist"
PROJECTS_URL = "https://cloudresourcemanager.googleapis.com/v1/projects"


class GeminiProvider(Provider):
    name = "gemini"

    def is_available(self) -> bool:
        if not GEMINI_CREDS_PATH.exists():
            return False
        settings = read_json_file(GEMINI_SETTINGS_PATH) or {}
        auth_type = (
            settings.get("security", {}).get("auth", {}).get("selectedType", "oauth-personal")
        )
        return auth_type in ("oauth-personal", "unknown", "")

    async def _get_access_token(self) -> tuple[str | None, str | None]:
        creds = read_json_file(GEMINI_CREDS_PATH)
        if not creds:
            return None, "Not configured — run `gemini` to authenticate"

        access_token = creds.get("access_token")
        id_token = creds.get("id_token")
        expiry_ms = creds.get("expiry_date")
        refresh_token = creds.get("refresh_token")

        expired = False
        if expiry_ms:
            expiry = datetime.fromtimestamp(float(expiry_ms) / 1000, tz=timezone.utc)
            expired = expiry < datetime.now(timezone.utc)

        if (not access_token or expired) and refresh_token:
            oauth_creds = find_gemini_oauth_credentials()
            if not oauth_creds:
                return None, "Token expired — run `gemini` to re-authenticate"
            client_id, client_secret = oauth_creds
            try:
                refreshed = await refresh_oauth_token(
                    GOOGLE_TOKEN_URL, client_id, client_secret, refresh_token
                )
                access_token = refreshed.get("access_token", access_token)
                id_token = refreshed.get("id_token", id_token)
                creds["access_token"] = access_token
                if id_token:
                    creds["id_token"] = id_token
                if refreshed.get("refresh_token"):
                    creds["refresh_token"] = refreshed["refresh_token"]
                expires_in = refreshed.get("expires_in", 3600)
                creds["expiry_date"] = (
                    datetime.now(timezone.utc).timestamp() + float(expires_in)
                ) * 1000
                write_json_file(GEMINI_CREDS_PATH, creds)
            except httpx.HTTPError:
                return None, "Token refresh failed — run `gemini` to re-authenticate"

        if not access_token:
            return None, "Not configured — run `gemini` to authenticate"

        return access_token, None

    async def _load_code_assist(
        self, client: httpx.AsyncClient, token: str
    ) -> tuple[str | None, str | None]:
        response = await client.post(
            LOAD_CODE_ASSIST_URL,
            headers={"Authorization": f"Bearer {token}"},
            json={"metadata": {"ideType": "GEMINI_CLI", "pluginType": "GEMINI"}},
        )
        if response.status_code != 200:
            return None, None

        data = response.json()
        project = data.get("cloudaicompanionProject")
        project_id = None
        if isinstance(project, str):
            project_id = project
        elif isinstance(project, dict):
            project_id = project.get("id") or project.get("projectId")

        tier_id = (data.get("currentTier") or {}).get("id")
        plan = None
        if tier_id == "standard-tier":
            plan = "Paid"
        elif tier_id == "free-tier":
            plan = "Free"
        elif tier_id == "legacy-tier":
            plan = "Legacy"

        return project_id, plan

    async def _discover_project(
        self, client: httpx.AsyncClient, token: str
    ) -> str | None:
        response = await client.get(
            PROJECTS_URL,
            headers={"Authorization": f"Bearer {token}"},
        )
        if response.status_code != 200:
            return None
        for project in response.json().get("projects", []):
            project_id = project.get("projectId", "")
            if project_id.startswith("gen-lang-client"):
                return project_id
            labels = project.get("labels", {})
            if labels.get("generative-language"):
                return project_id
        return None

    def _parse_quota_buckets(self, data: dict) -> list[QuotaWindow]:
        buckets = data.get("buckets") or data.get("quotaBuckets") or []
        model_best: dict[str, dict] = {}

        for bucket in buckets:
            model_id = bucket.get("modelId", "unknown")
            remaining = bucket.get("remainingFraction")
            if remaining is None:
                continue
            if model_id not in model_best or remaining < model_best[model_id]["remaining"]:
                model_best[model_id] = {
                    "remaining": float(remaining),
                    "reset_time": bucket.get("resetTime"),
                }

        windows: list[QuotaWindow] = []
        for model_id, info in sorted(model_best.items(), key=lambda x: x[1]["remaining"]):
            used_percent = max(0.0, min(100.0, (1 - info["remaining"]) * 100))
            reset_at = None
            reset_str = info.get("reset_time")
            if reset_str:
                try:
                    reset_at = datetime.fromisoformat(reset_str.replace("Z", "+00:00"))
                except ValueError:
                    pass
            label = model_id.split("/")[-1] if "/" in model_id else model_id
            windows.append(
                QuotaWindow(label=label, used_percent=used_percent, reset_at=reset_at)
            )

        return windows

    async def fetch(self) -> UsageData:
        access_token, error = await self._get_access_token()
        if error or not access_token:
            return UsageData(
                provider=self.name,
                error=error or "Not configured",
                fetched_at=datetime.now(timezone.utc),
            )

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                project_id, plan = await self._load_code_assist(client, access_token)
                if not project_id:
                    project_id = await self._discover_project(client, access_token)

                body: dict = {}
                if project_id:
                    body["project"] = project_id

                response = await client.post(
                    QUOTA_URL,
                    headers={"Authorization": f"Bearer {access_token}"},
                    json=body,
                )
                response.raise_for_status()
                quota_data = response.json()

        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 401:
                return UsageData(
                    provider=self.name,
                    error="Token expired — run `gemini` to re-authenticate",
                    fetched_at=datetime.now(timezone.utc),
                )
            return UsageData(
                provider=self.name,
                error=f"HTTP {exc.response.status_code}",
                fetched_at=datetime.now(timezone.utc),
            )
        except httpx.RequestError as exc:
            return UsageData(
                provider=self.name,
                error=f"Request failed: {exc}",
                fetched_at=datetime.now(timezone.utc),
            )

        creds = read_json_file(GEMINI_CREDS_PATH) or {}
        claims = decode_jwt_claims(creds.get("id_token"))
        hosted_domain = claims.get("hd")
        if plan == "Free" and hosted_domain:
            plan = "Workspace"

        windows = self._parse_quota_buckets(quota_data)
        return UsageData(
            provider=self.name,
            identity=claims.get("email"),
            plan=plan,
            windows=windows,
            fetched_at=datetime.now(timezone.utc),
        )
