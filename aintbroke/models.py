"""Data models for aintbroke."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class QuotaWindow:
    label: str
    used_percent: float
    reset_at: datetime | None = None
    limit: str | None = None


@dataclass
class CreditBalance:
    total: float
    granted: float | None = None
    paid: float | None = None
    currency: str = "USD"


@dataclass
class ModelUsage:
    model_id: str
    provider: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float | None = None
    computed_cost_usd: float | None = None


@dataclass
class ProjectSummary:
    project_path: str
    project_name: str
    models_used: list[ModelUsage] = field(default_factory=list)
    total_cost_usd: float = 0.0
    total_tokens: int = 0
    sessions: int = 0
    first_used: datetime | None = None
    last_used: datetime | None = None


@dataclass
class WorthRatio:
    paid_amount: float
    used_value: float
    ratio: float
    label: str
    period: str


@dataclass
class UsageData:
    provider: str
    identity: str | None = None
    plan: str | None = None
    windows: list[QuotaWindow] = field(default_factory=list)
    credits: CreditBalance | None = None
    model_usage: list[ModelUsage] | None = None
    spend: dict[str, float] | None = None
    fetched_at: datetime = field(default_factory=datetime.now)
    error: str | None = None


@dataclass
class UsageSnapshot:
    provider: str
    timestamp: datetime
    windows: list[QuotaWindow]
    credits: CreditBalance | None = None
    spend: dict[str, float] | None = None
    model_usage: list[ModelUsage] | None = None
    raw_json: dict | None = None
