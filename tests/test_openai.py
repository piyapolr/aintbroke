"""Unit tests for OpenAI provider."""

from __future__ import annotations

import re

import pytest

from aintbroke.providers.openai import OpenAIProvider


@pytest.mark.asyncio
async def test_openai_fetch_costs(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("OPENAI_ADMIN_KEY", "test-key")
    httpx_mock.add_response(
        url=re.compile(r"https://api\.openai\.com/v1/organization/costs"),
        json={
            "data": [
                {
                    "start_time": 1700000000,
                    "results": [{"amount": {"value": 12.5}}],
                }
            ]
        },
    )
    httpx_mock.add_response(
        url=re.compile(r"https://api\.openai\.com/v1/organization/usage/completions"),
        json={"data": []},
    )
    provider = OpenAIProvider()
    data = await provider.fetch()
    assert data.spend is not None
    assert data.spend["30d"] == 12.5


@pytest.mark.asyncio
async def test_openai_not_configured(monkeypatch) -> None:
    monkeypatch.delenv("OPENAI_ADMIN_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    provider = OpenAIProvider()
    data = await provider.fetch()
    assert "Not configured" in (data.error or "")
