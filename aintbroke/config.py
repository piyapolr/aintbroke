"""Configuration loading for aintbroke."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

DEFAULT_CONFIG_PATH = Path.home() / ".config" / "aintbroke" / "config.toml"

PROVIDER_ENV_KEYS: dict[str, list[str]] = {
    "claude": ["ANTHROPIC_ADMIN_KEY"],
    "openai": ["OPENAI_ADMIN_KEY", "OPENAI_API_KEY"],
    "codex": [],
    "gemini": [],
    "openrouter": ["OPENROUTER_API_KEY"],
    "deepseek": ["DEEPSEEK_API_KEY"],
    "opencode": [],
    "grok": ["XAI_API_KEY"],
}

ALL_PROVIDERS = list(PROVIDER_ENV_KEYS.keys())

DEFAULT_PROVIDER_CONFIG: dict[str, dict[str, Any]] = {
    name: {"enabled": True} for name in ALL_PROVIDERS
}


@dataclass
class ProviderConfig:
    enabled: bool = True
    source: str = "auto"
    budget_monthly: float | None = None


@dataclass
class DisplayConfig:
    refresh_interval: int = 120
    currency: str = "USD"


@dataclass
class Config:
    providers: dict[str, ProviderConfig] = field(default_factory=dict)
    display: DisplayConfig = field(default_factory=DisplayConfig)
    pricing: dict[str, Any] = field(default_factory=dict)

    def get_provider(self, name: str) -> ProviderConfig:
        return self.providers.get(name, ProviderConfig())

    def enabled_providers(self) -> list[str]:
        return [name for name in ALL_PROVIDERS if self.get_provider(name).enabled]


def _parse_provider_config(raw: dict[str, Any]) -> ProviderConfig:
    return ProviderConfig(
        enabled=raw.get("enabled", True),
        source=raw.get("source", "auto"),
        budget_monthly=raw.get("budget_monthly"),
    )


def load_config(path: Path | None = None) -> Config:
    """Load config from TOML file, falling back to defaults."""
    config_path = path or DEFAULT_CONFIG_PATH
    raw: dict[str, Any] = {}

    if config_path.exists():
        with config_path.open("rb") as f:
            raw = tomllib.load(f)

    providers: dict[str, ProviderConfig] = {}
    raw_providers = raw.get("providers", {})
    for name in ALL_PROVIDERS:
        if name in raw_providers:
            providers[name] = _parse_provider_config(raw_providers[name])
        else:
            providers[name] = ProviderConfig()

    display_raw = raw.get("display", {})
    display = DisplayConfig(
        refresh_interval=display_raw.get("refresh_interval", 120),
        currency=display_raw.get("currency", "USD"),
    )

    return Config(
        providers=providers,
        display=display,
        pricing=raw.get("pricing", {}),
    )


def get_api_key(provider: str, config: Config | None = None) -> str | None:
    """Resolve API key from env vars for a provider."""
    for env_var in PROVIDER_ENV_KEYS.get(provider, []):
        value = os.environ.get(env_var)
        if value:
            return value
    return None


def save_config(config: Config, path: Path | None = None) -> None:
    """Save config to TOML file (minimal writer for config commands)."""
    config_path = path or DEFAULT_CONFIG_PATH
    config_path.parent.mkdir(parents=True, exist_ok=True)

    lines: list[str] = []
    for name, prov in config.providers.items():
        lines.append(f"[providers.{name}]")
        lines.append(f"enabled = {str(prov.enabled).lower()}")
        if prov.source != "auto":
            lines.append(f'source = "{prov.source}"')
        if prov.budget_monthly is not None:
            lines.append(f"budget_monthly = {prov.budget_monthly:.2f}")
        lines.append("")

    lines.append("[display]")
    lines.append(f"refresh_interval = {config.display.refresh_interval}")
    lines.append(f'currency = "{config.display.currency}"')
    lines.append("")

    config_path.write_text("\n".join(lines), encoding="utf-8")
