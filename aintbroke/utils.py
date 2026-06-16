"""Shared utilities: OAuth token refresh, JWT decode, time formatting."""

from __future__ import annotations

import base64
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx
import jwt

GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


def format_duration(seconds: float) -> str:
    """Format seconds as human-readable duration (e.g. '2h 15m')."""
    if seconds <= 0:
        return "now"
    total = int(seconds)
    days, remainder = divmod(total, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes or not parts:
        parts.append(f"{minutes}m")
    return " ".join(parts)


def format_reset(reset_at: datetime | None) -> str:
    """Format time until quota reset."""
    if reset_at is None:
        return "—"
    now = datetime.now(timezone.utc)
    if reset_at.tzinfo is None:
        reset_at = reset_at.replace(tzinfo=timezone.utc)
    delta = (reset_at - now).total_seconds()
    if delta <= 0:
        return "now"
    return format_duration(delta)


def decode_jwt_claims(token: str | None) -> dict[str, Any]:
    """Decode JWT claims without verification (for expiry/email extraction)."""
    if not token:
        return {}
    try:
        return jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        return _manual_jwt_decode(token)


def _manual_jwt_decode(token: str) -> dict[str, Any]:
    try:
        payload = token.split(".")[1]
        payload += "=" * (4 - len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, json.JSONDecodeError, ValueError):
        return {}


def jwt_expiry(token: str | None) -> datetime | None:
    """Return JWT expiry as UTC datetime."""
    claims = decode_jwt_claims(token)
    exp = claims.get("exp")
    if exp is None:
        return None
    return datetime.fromtimestamp(float(exp), tz=timezone.utc)


def is_token_expired(token: str | None, buffer_seconds: int = 60) -> bool:
    """Check if a JWT token is expired (with optional buffer)."""
    expiry = jwt_expiry(token)
    if expiry is None:
        return False
    now = datetime.now(timezone.utc)
    return expiry <= now + timedelta(seconds=buffer_seconds)


async def refresh_oauth_token(
    token_url: str,
    client_id: str,
    client_secret: str | None,
    refresh_token: str,
    timeout: float = 15.0,
) -> dict[str, Any]:
    """Exchange a refresh token for new access credentials."""
    data: dict[str, str] = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
        "client_id": client_id,
    }
    if client_secret:
        data["client_secret"] = client_secret

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(token_url, data=data)
        response.raise_for_status()
        return response.json()


def read_json_file(path: Path) -> dict[str, Any] | None:
    """Read a JSON file, returning None if missing or invalid."""
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def write_json_file(path: Path, data: dict[str, Any]) -> None:
    """Write data to a JSON file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def find_gemini_oauth_credentials() -> tuple[str, str] | None:
    """Extract Gemini CLI OAuth client ID and secret from the installed binary."""
    gemini_path = shutil.which("gemini")
    if not gemini_path:
        return None

    resolved = Path(gemini_path).resolve()
    search_roots = [
        resolved.parent,
        resolved.parent.parent,
        Path.home() / ".local/share/mise/installs/node",
    ]

    oauth2_paths: list[Path] = []
    for root in search_roots:
        if root.exists():
            oauth2_paths.extend(root.rglob("oauth2.js"))
            oauth2_paths.extend(root.rglob("**/code_assist/oauth2.js"))

    # Also search bundle files for embedded credentials
    if gemini_path:
        bundle_dir = resolved.parent
        if bundle_dir.name == "bundle" or (bundle_dir / "bundle").exists():
            bundle = bundle_dir / "bundle" if (bundle_dir / "bundle").exists() else bundle_dir
            oauth2_paths.extend(bundle.glob("*.js"))

    seen: set[Path] = set()
    for path in oauth2_paths:
        if path in seen:
            continue
        seen.add(path)
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        creds = _extract_oauth_from_text(text)
        if creds:
            return creds

    return None


def _extract_oauth_from_text(text: str) -> tuple[str, str] | None:
    patterns = [
        (
            r'OAUTH_CLIENT_ID\s*=\s*["\']([^"\']+)["\']',
            r'OAUTH_CLIENT_SECRET\s*=\s*["\']([^"\']+)["\']',
        ),
        (
            r'clientId:\s*["\']([^"\']+)["\']',
            r'clientSecret:\s*["\']([^"\']+)["\']',
        ),
        (
            r'"client_id"\s*:\s*"([^"]+)"',
            r'"client_secret"\s*:\s*"([^"]+)"',
        ),
    ]
    for id_pat, secret_pat in patterns:
        id_match = re.search(id_pat, text)
        secret_match = re.search(secret_pat, text)
        if id_match and secret_match:
            return id_match.group(1), secret_match.group(1)
    return None


def unix_to_datetime(value: int | float | None) -> datetime | None:
    """Convert unix timestamp to UTC datetime."""
    if value is None:
        return None
    return datetime.fromtimestamp(float(value), tz=timezone.utc)
