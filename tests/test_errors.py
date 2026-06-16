"""Tests for error message formatting."""

from __future__ import annotations

import httpx

from aintbroke.errors import format_http_error, format_request_error, not_configured


def test_not_configured_includes_hint() -> None:
    msg = not_configured("deepseek")
    assert "DEEPSEEK_API_KEY" in msg


def test_format_http_error_rate_limit() -> None:
    request = httpx.Request("GET", "https://api.example.com")
    response = httpx.Response(429, request=request, headers={"retry-after": "30"})
    exc = httpx.HTTPStatusError("rate limited", request=request, response=response)
    assert "Rate limited" in format_http_error(exc)
    assert "30" in format_http_error(exc)


def test_format_http_error_unauthorized() -> None:
    request = httpx.Request("GET", "https://api.example.com")
    response = httpx.Response(401, request=request)
    exc = httpx.HTTPStatusError("unauthorized", request=request, response=response)
    assert "expired" in format_http_error(exc).lower()


def test_format_request_error_offline() -> None:
    request = httpx.Request("GET", "https://api.example.com")
    exc = httpx.ConnectError("connection refused", request=request)
    assert "Offline" in format_request_error(exc)
