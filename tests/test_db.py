"""Tests for local SQLite storage."""

from __future__ import annotations

from datetime import datetime

from aintbroke.db import (
    get_latest_snapshot,
    save_snapshot,
    snapshot_to_usage_data,
)
from aintbroke.models import QuotaWindow, UsageData


def test_save_and_load_snapshot(tmp_db) -> None:
    data = UsageData(
        provider="codex",
        windows=[QuotaWindow(label="Session", used_percent=42.0)],
        fetched_at=datetime.now(),
    )
    save_snapshot(data)
    snap = get_latest_snapshot("codex")
    assert snap is not None
    assert snap.windows[0].used_percent == 42.0

    usage = snapshot_to_usage_data(snap, stale=True)
    assert usage.error is not None
    assert "stale" in usage.error.lower()
