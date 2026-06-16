"""Worth ratio calculator."""

from __future__ import annotations

from aintbroke.config import Config, load_config
from aintbroke.models import ModelUsage, UsageData, WorthRatio
from aintbroke.pricing import compute_cost, load_pricing

PAY_PER_USE_PROVIDERS = {"openrouter", "deepseek", "opencode"}

WORTH_LABELS = [
    (1.5, "GREAT DEAL"),
    (1.0, "Good"),
    (0.5, "Underutilized"),
    (0.0, "Wasteful"),
]


def _label_for_ratio(ratio: float) -> str:
    for threshold, label in WORTH_LABELS:
        if ratio >= threshold:
            return label
    return "Wasteful"


def _used_value(data: UsageData, pricing_table: dict | None = None) -> float:
    """Calculate total consumed value at API rates."""
    total = 0.0
    if not data.model_usage:
        return total

    for model in data.model_usage:
        if model.cost_usd is not None:
            total += model.cost_usd
        elif model.computed_cost_usd is not None:
            total += model.computed_cost_usd
        else:
            cost = compute_cost(
                model.model_id,
                model.provider,
                model.input_tokens,
                model.output_tokens,
                model.cache_read_tokens,
                model.cache_write_tokens,
                model.reasoning_tokens,
                pricing_table,
            )
            if cost:
                total += cost
    return round(total, 2)


def calculate_worth_ratio(
    data: UsageData,
    config: Config | None = None,
) -> WorthRatio | None:
    """Calculate worth ratio for a provider's usage data."""
    config = config or load_config()
    provider_config = config.get_provider(data.provider)

    if data.provider in PAY_PER_USE_PROVIDERS:
        return WorthRatio(
            paid_amount=0.0,
            used_value=_used_value(data),
            ratio=0.0,
            label="Pay per use",
            period="n/a",
        )

    budget = provider_config.budget_monthly
    if not budget or budget <= 0:
        return None

    used = _used_value(data, load_pricing())
    ratio = used / budget if budget > 0 else 0.0

    return WorthRatio(
        paid_amount=budget,
        used_value=used,
        ratio=round(ratio, 2),
        label=_label_for_ratio(ratio),
        period="monthly",
    )


def aggregate_model_usage(all_data: list[UsageData]) -> list[ModelUsage]:
    """Aggregate per-model usage across all providers."""
    merged: dict[tuple[str, str], ModelUsage] = {}

    for data in all_data:
        if not data.model_usage:
            continue
        for model in data.model_usage:
            key = (model.provider, model.model_id)
            if key not in merged:
                merged[key] = ModelUsage(
                    model_id=model.model_id,
                    provider=model.provider,
                    input_tokens=0,
                    output_tokens=0,
                    cache_read_tokens=0,
                    cache_write_tokens=0,
                    reasoning_tokens=0,
                    cost_usd=0.0,
                )
            existing = merged[key]
            existing.input_tokens += model.input_tokens
            existing.output_tokens += model.output_tokens
            existing.cache_read_tokens += model.cache_read_tokens
            existing.cache_write_tokens += model.cache_write_tokens
            existing.reasoning_tokens += model.reasoning_tokens
            existing.total_tokens += model.total_tokens
            cost = model.cost_usd or model.computed_cost_usd or 0.0
            existing.cost_usd = (existing.cost_usd or 0.0) + cost

    return sorted(merged.values(), key=lambda m: m.cost_usd or 0, reverse=True)
