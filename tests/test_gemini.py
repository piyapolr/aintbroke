"""Unit tests for Gemini provider."""

from __future__ import annotations

import json
from datetime import datetime, timezone

import pytest

from aintbroke.providers.gemini import GEMINI_CREDS_PATH, GEMINI_SETTINGS_PATH, GeminiProvider


@pytest.mark.asyncio
async def test_gemini_not_configured(monkeypatch, tmp_path) -> None:
    creds_path = tmp_path / ".gemini" / "oauth_creds.json"
    monkeypatch.setattr("aintbroke.providers.gemini.GEMINI_CREDS_PATH", creds_path)
    provider = GeminiProvider()
    data = await provider.fetch()
    assert "Not configured" in (data.error or "")


@pytest.mark.asyncio
async def test_gemini_quota_fetch(httpx_mock, monkeypatch, tmp_path) -> None:
    gemini_dir = tmp_path / ".gemini"
    gemini_dir.mkdir(parents=True)
    creds_path = gemini_dir / "oauth_creds.json"
    settings_path = gemini_dir / "settings.json"
    future_ms = (datetime.now(timezone.utc).timestamp() + 3600) * 1000
    creds_path.write_text(
        json.dumps({"access_token": "test-token", "expiry_date": future_ms}),
        encoding="utf-8",
    )
    settings_path.write_text(
        json.dumps({"security": {"auth": {"selectedType": "oauth-personal"}}}),
        encoding="utf-8",
    )
    monkeypatch.setattr("aintbroke.providers.gemini.GEMINI_CREDS_PATH", creds_path)
    monkeypatch.setattr("aintbroke.providers.gemini.GEMINI_SETTINGS_PATH", settings_path)

    httpx_mock.add_response(
        url="https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist",
        json={"currentTier": {"id": "free-tier"}, "cloudaicompanionProject": "gen-lang-client-123"},
    )
    httpx_mock.add_response(
        url="https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota",
        json={
            "buckets": [
                {"modelId": "gemini-2.5-pro", "remainingFraction": 0.7, "resetTime": "2026-06-17T00:00:00Z"},
                {"modelId": "gemini-2.5-flash", "remainingFraction": 0.9},
            ]
        },
    )

    provider = GeminiProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.plan == "Free"
    assert len(data.windows) == 2
    assert data.windows[0].used_percent == pytest.approx(30.0, abs=0.1)


def test_gemini_is_available(monkeypatch, tmp_path) -> None:
    creds_path = tmp_path / ".gemini" / "oauth_creds.json"
    settings_path = tmp_path / ".gemini" / "settings.json"
    monkeypatch.setattr("aintbroke.providers.gemini.GEMINI_CREDS_PATH", creds_path)
    monkeypatch.setattr("aintbroke.providers.gemini.GEMINI_SETTINGS_PATH", settings_path)
    provider = GeminiProvider()
    assert provider.is_available() is False
    creds_path.parent.mkdir(parents=True)
    creds_path.write_text("{}", encoding="utf-8")
    settings_path.write_text(
        json.dumps({"security": {"auth": {"selectedType": "oauth-personal"}}}),
        encoding="utf-8",
    )
    assert provider.is_available() is True