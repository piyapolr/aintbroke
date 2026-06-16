"""Tests for worth ratio calculator."""

from __future__ import annotations

from aintbroke.config import Config, ProviderConfig
from aintbroke.cost import calculate_worth_ratio
from aintbroke.models import ModelUsage, UsageData


def test_pay_per_use_provider() -> None:
    data = UsageData(
        provider="deepseek",
        model_usage=[
            ModelUsage(
                model_id="deepseek-v4-flash",
                provider="deepseek",
                input_tokens=1_000_000,
                output_tokens=0,
                cost_usd=0.14,
            )
        ],
    )
    ratio = calculate_worth_ratio(data)
    assert ratio is not None
    assert ratio.label == "Pay per use"


def test_worth_ratio_great_deal() -> None:
    cfg = Config()
    cfg.providers["grok"] = ProviderConfig(budget_monthly=10.0)
    data = UsageData(
        provider="grok",
        model_usage=[
            ModelUsage(
                model_id="grok-4.3",
                provider="xai",
                input_tokens=10_000_000,
                output_tokens=5_000_000,
                cost_usd=20.0,
            )
        ],
    )
    ratio = calculate_worth_ratio(data, cfg)
    assert ratio is not None
    assert ratio.ratio >= 1.5
    assert ratio.label == "GREAT DEAL"
