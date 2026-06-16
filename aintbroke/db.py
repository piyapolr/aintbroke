"""Local SQLite manager for snapshots and model usage history."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from dataclasses import asdict
from datetime import date, datetime
from pathlib import Path

from aintbroke.models import CreditBalance, ModelUsage, QuotaWindow, UsageData, UsageSnapshot

DB_PATH = Path.home() / ".local" / "share" / "aintbroke" / "aintbroke.db"


def get_connection() -> sqlite3.Connection:
    """Get a connection to the local aintbroke database."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            provider TEXT NOT NULL,
            quota_state TEXT,
            credits TEXT,
            spend TEXT,
            model_usage TEXT,
            raw_json TEXT
        );

        CREATE TABLE IF NOT EXISTS model_usage_daily (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT NOT NULL,
            provider TEXT NOT NULL,
            model_id TEXT NOT NULL,
            input_tokens INTEGER DEFAULT 0,
            output_tokens INTEGER DEFAULT 0,
            cache_read INTEGER DEFAULT 0,
            cache_write INTEGER DEFAULT 0,
            reasoning_tokens INTEGER DEFAULT 0,
            cost_usd REAL DEFAULT 0,
            UNIQUE(date, provider, model_id)
        );

        CREATE INDEX IF NOT EXISTS idx_snapshots_provider_ts
            ON snapshots(provider, timestamp);
        CREATE INDEX IF NOT EXISTS idx_model_usage_date
            ON model_usage_daily(date, provider);

        CREATE TABLE IF NOT EXISTS backfill_state (
            provider TEXT PRIMARY KEY,
            completed_at TEXT NOT NULL
        );
        """
    )
    conn.commit()


def _serialize_value(obj: object) -> object:
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if hasattr(obj, "__dataclass_fields__"):
        return {k: _serialize_value(v) for k, v in asdict(obj).items()}  # type: ignore[call-overload]
    if isinstance(obj, list):
        return [_serialize_value(item) for item in obj]
    if isinstance(obj, dict):
        return {k: _serialize_value(v) for k, v in obj.items()}
    return obj


def _serialize_dataclass(obj: object) -> dict:
    result = _serialize_value(obj)
    return result if isinstance(result, dict) else {}


def save_snapshot(data: UsageData) -> None:
    """Save a usage snapshot to the local database."""
    conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO snapshots (timestamp, provider, quota_state, credits, spend, model_usage)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                data.fetched_at.isoformat(),
                data.provider,
                json.dumps([_serialize_dataclass(w) for w in data.windows]),
                json.dumps(_serialize_dataclass(data.credits)) if data.credits else None,
                json.dumps(data.spend) if data.spend else None,
                json.dumps([_serialize_dataclass(m) for m in data.model_usage])
                if data.model_usage
                else None,
            ),
        )
        conn.commit()
    finally:
        conn.close()


def save_model_usage_daily(
    usage_date: date,
    provider: str,
    model_usage: list[ModelUsage],
) -> None:
    """Upsert daily model usage records."""
    conn = get_connection()
    try:
        for model in model_usage:
            cost = model.cost_usd or model.computed_cost_usd or 0.0
            conn.execute(
                """
                INSERT INTO model_usage_daily
                    (date, provider, model_id, input_tokens, output_tokens,
                     cache_read, cache_write, reasoning_tokens, cost_usd)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(date, provider, model_id) DO UPDATE SET
                    input_tokens = excluded.input_tokens,
                    output_tokens = excluded.output_tokens,
                    cache_read = excluded.cache_read,
                    cache_write = excluded.cache_write,
                    reasoning_tokens = excluded.reasoning_tokens,
                    cost_usd = excluded.cost_usd
                """,
                (
                    usage_date.isoformat(),
                    provider,
                    model.model_id,
                    model.input_tokens,
                    model.output_tokens,
                    model.cache_read_tokens,
                    model.cache_write_tokens,
                    model.reasoning_tokens,
                    cost,
                ),
            )
        conn.commit()
    finally:
        conn.close()


def get_latest_snapshot(provider: str) -> UsageSnapshot | None:
    """Return the most recent snapshot for a provider."""
    conn = get_connection()
    try:
        row = conn.execute(
            """
            SELECT * FROM snapshots
            WHERE provider = ?
            ORDER BY timestamp DESC
            LIMIT 1
            """,
            (provider,),
        ).fetchone()
        if not row:
            return None
        windows_raw = json.loads(row["quota_state"] or "[]")
        windows = [
            QuotaWindow(
                label=w["label"],
                used_percent=w["used_percent"],
                reset_at=datetime.fromisoformat(w["reset_at"]) if w.get("reset_at") else None,
            )
            for w in windows_raw
        ]
        credits = None
        if row["credits"]:
            credits = CreditBalance(**json.loads(row["credits"]))
        spend = json.loads(row["spend"]) if row["spend"] else None
        return UsageSnapshot(
            provider=row["provider"],
            timestamp=datetime.fromisoformat(row["timestamp"]),
            windows=windows,
            credits=credits,
            spend=spend,
        )
    finally:
        conn.close()


def snapshot_to_usage_data(snapshot: UsageSnapshot, *, stale: bool = False) -> UsageData:
    """Convert a stored snapshot back into UsageData."""
    error = "[stale] Showing last-known data" if stale else None
    return UsageData(
        provider=snapshot.provider,
        windows=snapshot.windows,
        credits=snapshot.credits,
        spend=snapshot.spend,
        model_usage=snapshot.model_usage,
        fetched_at=snapshot.timestamp,
        error=error,
    )


def get_snapshots(
    provider: str | None = None,
    days: int = 90,
) -> list[UsageSnapshot]:
    """Query historical snapshots."""
    conn = get_connection()
    try:
        query = "SELECT * FROM snapshots WHERE timestamp >= datetime('now', ?)"
        params: list = [f"-{days} days"]
        if provider:
            query += " AND provider = ?"
            params.append(provider)
        query += " ORDER BY timestamp DESC"

        rows = conn.execute(query, params).fetchall()
        snapshots: list[UsageSnapshot] = []
        for row in rows:
            windows_raw = json.loads(row["quota_state"] or "[]")
            windows = [
                QuotaWindow(
                    label=w["label"],
                    used_percent=w["used_percent"],
                    reset_at=datetime.fromisoformat(w["reset_at"])
                    if w.get("reset_at")
                    else None,
                )
                for w in windows_raw
            ]
            credits = None
            if row["credits"]:
                c = json.loads(row["credits"])
                credits = CreditBalance(**c)
            spend = json.loads(row["spend"]) if row["spend"] else None
            snapshots.append(
                UsageSnapshot(
                    provider=row["provider"],
                    timestamp=datetime.fromisoformat(row["timestamp"]),
                    windows=windows,
                    credits=credits,
                    spend=spend,
                )
            )
        return snapshots
    finally:
        conn.close()


def get_model_usage_daily(
    provider: str | None = None,
    days: int = 90,
) -> list[dict]:
    """Query daily model usage records."""
    conn = get_connection()
    try:
        query = "SELECT * FROM model_usage_daily WHERE date >= date('now', ?)"
        params: list = [f"-{days} days"]
        if provider:
            query += " AND provider = ?"
            params.append(provider)
        query += " ORDER BY date ASC"
        rows = conn.execute(query, params).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_daily_spend_by_provider(provider: str, days: int = 90) -> list[tuple[date, float]]:
    """Aggregate daily spend for a provider."""
    rows = get_model_usage_daily(provider=provider, days=days)
    daily: dict[date, float] = defaultdict(float)
    for row in rows:
        d = date.fromisoformat(row["date"])
        daily[d] += float(row["cost_usd"] or 0)
    return sorted(daily.items())


def get_quota_history(
    provider: str,
    label: str = "Weekly",
    days: int = 90,
) -> list[tuple[datetime, float]]:
    """Extract quota window usage % from snapshots over time."""
    snapshots = get_snapshots(provider=provider, days=days)
    history: list[tuple[datetime, float]] = []
    for snap in reversed(snapshots):
        for window in snap.windows:
            if window.label == label or (not history and window.label):
                history.append((snap.timestamp, window.used_percent))
                break
    return history
