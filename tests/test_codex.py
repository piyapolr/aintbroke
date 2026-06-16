"""Unit tests for Codex provider."""

from __future__ import annotations

import json

import pytest

from aintbroke.providers.codex import CodexProvider


@pytest.mark.asyncio
async def test_codex_not_configured(monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".codex" / "auth.json"
    monkeypatch.setattr("aintbroke.providers.codex.CODEX_AUTH_PATH", auth_path)
    provider = CodexProvider()
    data = await provider.fetch()
    assert "Not configured" in (data.error or "")


@pytest.mark.asyncio
async def test_codex_wham_fetch(httpx_mock, monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".codex" / "auth.json"
    auth_path.parent.mkdir(parents=True)
    auth_path.write_text(
        json.dumps({"tokens": {"access_token": "test-token"}}),
        encoding="utf-8",
    )
    monkeypatch.setattr("aintbroke.providers.codex.CODEX_AUTH_PATH", auth_path)
    monkeypatch.setattr("aintbroke.providers.codex.shutil.which", lambda _: None)

    httpx_mock.add_response(
        url="https://chatgpt.com/backend-api/wham/usage",
        json={
            "email": "user@example.com",
            "plan_type": "free",
            "rate_limit": {
                "primary_window": {"used_percent": 25.0, "reset_after_seconds": 3600},
                "secondary_window": {"used_percent": 10.0, "reset_after_seconds": 86400},
            },
            "credits": {"balance": 5.0},
        },
    )

    provider = CodexProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.identity == "user@example.com"
    assert len(data.windows) == 2
    assert data.windows[0].label == "Session"
    assert data.credits is not None
    assert data.credits.total == 5.0


def test_codex_is_available(monkeypatch, tmp_path) -> None:
    auth_path = tmp_path / ".codex" / "auth.json"
    monkeypatch.setattr("aintbroke.providers.codex.CODEX_AUTH_PATH", auth_path)
    provider = CodexProvider()
    assert provider.is_available() is False
    auth_path.parent.mkdir(parents=True)
    auth_path.write_text("{}", encoding="utf-8")
    assert provider.is_available() is True