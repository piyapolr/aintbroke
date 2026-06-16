"""Unit tests for Grok provider."""

from __future__ import annotations

import json

import pytest

from aintbroke.providers.grok import GROK_AUTH_PATH, GrokProvider


@pytest.mark.asyncio
async def test_grok_not_configured(monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".grok" / "auth.json"
    monkeypatch.setattr("aintbroke.providers.grok.GROK_AUTH_PATH", auth_path)
    provider = GrokProvider()
    data = await provider.fetch()
    assert "Not configured" in (data.error or "")


@pytest.mark.asyncio
async def test_grok_api_key_fetch(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("XAI_API_KEY", "xai-test-key")
    httpx_mock.add_response(
        url="https://api.x.ai/v1/api-key",
        json={"name": "my-key", "team_id": "team-1", "acl": "admin"},
    )

    provider = GrokProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.identity == "my-key"
    assert data.plan == "admin"


@pytest.mark.asyncio
async def test_grok_oauth_identity_fallback(monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".grok" / "auth.json"
    auth_path.parent.mkdir(parents=True)
    future = "2099-01-01T00:00:00Z"
    auth_path.write_text(
        json.dumps(
            {
                "https://auth.x.ai": {
                    "email": "user@example.com",
                    "auth_mode": "oidc",
                    "expires_at": future,
                    "key": "eyJhbGciOiJub25lIn0.eyJlbWFpbCI6InVzZXJAZXhhbXBsZS5jb20ifQ.",
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("aintbroke.providers.grok.GROK_AUTH_PATH", auth_path)

    async def _no_billing(_self: GrokProvider) -> None:
        return None

    monkeypatch.setattr(GrokProvider, "_fetch_billing_rpc", _no_billing)

    provider = GrokProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.identity == "user@example.com"
    assert data.plan == "SuperGrok"


def test_grok_is_available(monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".grok" / "auth.json"
    monkeypatch.setattr("aintbroke.providers.grok.GROK_AUTH_PATH", auth_path)
    provider = GrokProvider()
    assert provider.is_available() is False
    monkeypatch.setenv("XAI_API_KEY", "xai-test")
    assert provider.is_available() is True