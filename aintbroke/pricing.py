"""Model pricing table and cost calculator."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

if sys.version_info >= (3, 11):
    import tomllib
else:
    import tomli as tomllib

from aintbroke.config import load_config

BUILTIN_PRICING_PATH = Path(__file__).parent / "pricing.toml"


@dataclass
class ModelPrice:
    input: float = 0.0
    output: float = 0.0
    cache_read: float = 0.0
    cache_write: float = 0.0
    reasoning: float = 0.0


def load_pricing() -> dict[str, dict[str, ModelPrice]]:
    """Load pricing from builtin TOML + user config overrides."""
    pricing: dict[str, dict[str, ModelPrice]] = {}

    if BUILTIN_PRICING_PATH.exists():
        with BUILTIN_PRICING_PATH.open("rb") as f:
            raw = tomllib.load(f)
        for provider, models in raw.items():
            pricing[provider] = {}
            for model_id, rates in models.items():
                pricing[provider][model_id] = ModelPrice(
                    input=rates.get("input", 0.0),
                    output=rates.get("output", 0.0),
                    cache_read=rates.get("cache_read", 0.0),
                    cache_write=rates.get("cache_write", 0.0),
                    reasoning=rates.get("reasoning", 0.0),
                )

    config = load_config()
    overrides = config.pricing.get("model_prices", {})
    for provider, models in overrides.items():
        if provider not in pricing:
            pricing[provider] = {}
        for model_id, rates in models.items():
            if isinstance(rates, dict):
                pricing[provider][model_id] = ModelPrice(
                    input=rates.get("input", 0.0),
                    output=rates.get("output", 0.0),
                    cache_read=rates.get("cache_read", 0.0),
                    cache_write=rates.get("cache_write", 0.0),
                    reasoning=rates.get("reasoning", 0.0),
                )

    return pricing


def compute_cost(
    model_id: str,
    provider: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    cache_read_tokens: int = 0,
    cache_write_tokens: int = 0,
    reasoning_tokens: int = 0,
    pricing: dict[str, dict[str, ModelPrice]] | None = None,
) -> float | None:
    """Compute cost in USD from token counts and pricing table."""
    table = pricing or load_pricing()
    provider_prices = table.get(provider, {})
    price = provider_prices.get(model_id)

    if not price:
        # Try fuzzy match (strip provider prefix)
        for mid, p in provider_prices.items():
            if model_id.endswith(mid) or mid in model_id:
                price = p
                break

    if not price:
        return None

    cost = (
        input_tokens * price.input
        + output_tokens * price.output
        + cache_read_tokens * price.cache_read
        + cache_write_tokens * price.cache_write
        + reasoning_tokens * price.reasoning
    ) / 1_000_000
    return round(cost, 4)
