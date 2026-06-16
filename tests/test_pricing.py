"""Tests for pricing calculator."""

from __future__ import annotations

from aintbroke.pricing import compute_cost, load_pricing


def test_load_pricing_has_defaults() -> None:
    pricing = load_pricing()
    assert "claude" in pricing
    assert "claude-opus-4.5" in pricing["claude"]


def test_compute_cost_basic() -> None:
    cost = compute_cost(
        "claude-sonnet-4.5",
        "claude",
        input_tokens=1_000_000,
        output_tokens=500_000,
    )
    assert cost is not None
    # 3.00 input + 7.50 output = 10.50 per spec pricing
    assert cost == 10.5


def test_compute_cost_unknown_model() -> None:
    assert compute_cost("unknown-model-xyz", "claude", input_tokens=1000) is None
