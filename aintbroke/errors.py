"""User-friendly error messages for provider fetch failures."""

from __future__ import annotations

import httpx

from aintbroke.models import UsageData

SETUP_HINTS: dict[str, str] = {
    "claude": "Set ANTHROPIC_ADMIN_KEY or run `claude` to authenticate",
    "openai": "Set OPENAI_ADMIN_KEY or OPENAI_API_KEY",
    "codex": "Run `codex` to authenticate (~/.codex/auth.json)",
    "gemini": "Run `gemini` to authenticate (~/.gemini/oauth_creds.json)",
    "openrouter": "Set OPENROUTER_API_KEY",
    "deepseek": "Set DEEPSEEK_API_KEY",
    "opencode": "Install OpenCode — DB at ~/.local/share/opencode/opencode.db",
    "grok": "Run `grok login` or set XAI_API_KEY",
}


def not_configured(provider: str) -> str:
    hint = SETUP_HINTS.get(provider, "Check provider setup guide")
    return f"Not configured — {hint}"


def format_http_error(exc: httpx.HTTPStatusError) -> str:
    """Convert HTTP errors into actionable messages."""
    status = exc.response.status_code
    retry_after = exc.response.headers.get("retry-after")

    if status == 401:
        return "Token expired — re-authenticate with the provider CLI"
    if status == 403:
        return "Access denied — check API key permissions"
    if status == 429:
        msg = "Rate limited"
        if retry_after:
            msg += f" — retry after {retry_after}s"
        return msg
    if status >= 500:
        return f"Provider unavailable (HTTP {status})"

    body = exc.response.text[:120].strip()
    if body:
        return f"HTTP {status}: {body}"
    return f"HTTP {status}"


def format_request_error(exc: httpx.RequestError) -> str:
    """Convert network errors into actionable messages."""
    if isinstance(exc, httpx.ConnectError):
        return "Offline — cannot reach provider API"
    if isinstance(exc, httpx.TimeoutException):
        return "Request timed out — provider may be slow or unreachable"
    return f"Request failed: {exc}"


def usage_data_with_error(
    provider: str,
    error: str,
    *,
    stale: bool = False,
) -> UsageData:
    """Build UsageData with a formatted error message."""
    from datetime import datetime

    prefix = "[stale] " if stale else ""
    return UsageData(
        provider=provider,
        error=f"{prefix}{error}",
        fetched_at=datetime.now(),
    )
