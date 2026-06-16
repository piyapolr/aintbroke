"""Unit tests for OpenRouter provider."""

from __future__ import annotations

import pytest

from aintbroke.providers.openrouter import OpenRouterProvider


@pytest.mark.asyncio
async def test_openrouter_fetch_credits(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    httpx_mock.add_response(
        url="https://openrouter.ai/api/v1/credits",
        json={"data": {"total_credits": 20.0, "total_usage": 11.58}},
    )
    httpx_mock.add_response(
        url="https://openrouter.ai/api/v1/key",
        json={
            "data": {
                "label": "my-key",
                "usage_daily": 1.5,
                "usage_weekly": 5.0,
                "usage_monthly": 11.58,
            }
        },
    )
    provider = OpenRouterProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.credits is not None
    assert data.credits.total == pytest.approx(8.42)
    assert data.spend is not None
    assert data.spend["7d"] == 5.0
