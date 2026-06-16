"""Unit tests for DeepSeek provider."""

from __future__ import annotations

import pytest

from aintbroke.providers.deepseek import DeepSeekProvider


@pytest.mark.asyncio
async def test_deepseek_fetch_balance(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    httpx_mock.add_response(
        url="https://api.deepseek.com/user/balance",
        json={
            "balance_infos": [
                {
                    "currency": "USD",
                    "total_balance": "12.50",
                    "granted_balance": "5.00",
                    "topped_up_balance": "7.50",
                }
            ]
        },
    )
    provider = DeepSeekProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.credits is not None
    assert data.credits.total == 12.5


@pytest.mark.asyncio
async def test_deepseek_not_configured(monkeypatch) -> None:
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    provider = DeepSeekProvider()
    assert provider.is_available() is False
    data = await provider.fetch()
    assert data.error is not None
    assert "Not configured" in data.error


@pytest.mark.asyncio
async def test_deepseek_rate_limited(httpx_mock, monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "test-key")
    httpx_mock.add_response(
        url="https://api.deepseek.com/user/balance",
        status_code=429,
        headers={"retry-after": "60"},
    )
    provider = DeepSeekProvider()
    data = await provider.fetch()
    assert data.error is not None
    assert "Rate limited" in data.error
