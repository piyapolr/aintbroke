"""Unit tests for Claude provider."""

from __future__ import annotations

import re

import pytest

from aintbroke.providers.claude import ClaudeProvider


@pytest.mark.asyncio
async def test_claude_admin_fetch(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("ANTHROPIC_ADMIN_KEY", "sk-ant-admin-test")
    httpx_mock.add_response(
        url=re.compile(r"https://api\.anthropic\.com/v1/organizations/cost_report"),
        json={"data": [{"starting_at": 1700000000, "results": [{"amount": 5.0}]}]},
    )
    httpx_mock.add_response(
        url=re.compile(r"https://api\.anthropic\.com/v1/organizations/usage_report/messages"),
        json={"data": []},
    )
    provider = ClaudeProvider()
    data = await provider.fetch()
    assert data.spend is not None


@pytest.mark.asyncio
async def test_claude_not_configured(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("ANTHROPIC_ADMIN_KEY", raising=False)
    creds_path = tmp_path / ".claude" / ".credentials.json"
    creds_path.parent.mkdir(parents=True)
    monkeypatch.setattr(
        "aintbroke.providers.claude.CLAUDE_CREDS_PATH",
        creds_path,
    )
    provider = ClaudeProvider()
    data = await provider.fetch()
    assert "Not configured" in (data.error or "")
