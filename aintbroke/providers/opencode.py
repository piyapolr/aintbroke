"""OpenCode provider — local SQLite DB reader."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from aintbroke.models import ModelUsage, ProjectSummary, UsageData
from aintbroke.pricing import compute_cost
from aintbroke.providers.base import Provider

OPENCODE_DB_PATH = Path.home() / ".local" / "share" / "opencode" / "opencode.db"


def _parse_model_id(model_json: str | None) -> str:
    if not model_json:
        return "unknown"
    try:
        data = json.loads(model_json)
        return data.get("id", "unknown")
    except json.JSONDecodeError:
        return model_json


def _parse_provider_id(model_json: str | None) -> str:
    if not model_json:
        return "opencode"
    try:
        data = json.loads(model_json)
        return data.get("providerID", "opencode")
    except json.JSONDecodeError:
        return "opencode"


class OpenCodeProvider(Provider):
    name = "opencode"

    def is_available(self) -> bool:
        return OPENCODE_DB_PATH.exists()

    def _query_sessions(self) -> list[sqlite3.Row]:
        conn = sqlite3.connect(OPENCODE_DB_PATH)
        conn.row_factory = sqlite3.Row
        try:
            return conn.execute(
                """
                SELECT directory, model, cost, tokens_input, tokens_output,
                       tokens_reasoning, tokens_cache_read, tokens_cache_write,
                       time_created, time_updated
                FROM session
                WHERE time_archived IS NULL OR time_archived = 0
                """
            ).fetchall()
        finally:
            conn.close()

    def get_project_summaries(self) -> list[ProjectSummary]:
        """Aggregate session data per project directory."""
        rows = self._query_sessions()
        projects: dict[str, dict] = defaultdict(
            lambda: {
                "sessions": 0,
                "total_cost": 0.0,
                "total_tokens": 0,
                "models": defaultdict(
                    lambda: {
                        "input": 0,
                        "output": 0,
                        "cache_read": 0,
                        "cache_write": 0,
                        "reasoning": 0,
                        "cost": 0.0,
                        "provider": "opencode",
                    }
                ),
                "first_used": None,
                "last_used": None,
            }
        )

        for row in rows:
            directory = row["directory"]
            model_id = _parse_model_id(row["model"])
            provider_id = _parse_provider_id(row["model"])
            cost = float(row["cost"] or 0)
            input_t = int(row["tokens_input"] or 0)
            output_t = int(row["tokens_output"] or 0)
            total_tokens = input_t + output_t

            proj = projects[directory]
            proj["sessions"] += 1
            proj["total_cost"] += cost
            proj["total_tokens"] += total_tokens

            m = proj["models"][model_id]
            m["input"] += input_t
            m["output"] += output_t
            m["cache_read"] += int(row["tokens_cache_read"] or 0)
            m["cache_write"] += int(row["tokens_cache_write"] or 0)
            m["reasoning"] += int(row["tokens_reasoning"] or 0)
            m["cost"] += cost
            m["provider"] = provider_id

            ts = row["time_created"]
            if ts:
                dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
                if proj["first_used"] is None or dt < proj["first_used"]:
                    proj["first_used"] = dt
                if proj["last_used"] is None or dt > proj["last_used"]:
                    proj["last_used"] = dt

        summaries: list[ProjectSummary] = []
        sorted_projects = sorted(
            projects.items(), key=lambda x: x[1]["total_cost"], reverse=True
        )
        for directory, data in sorted_projects:
            models_used = [
                ModelUsage(
                    model_id=mid,
                    provider=info["provider"],
                    input_tokens=info["input"],
                    output_tokens=info["output"],
                    cache_read_tokens=info["cache_read"],
                    cache_write_tokens=info["cache_write"],
                    reasoning_tokens=info["reasoning"],
                    total_tokens=info["input"] + info["output"],
                    cost_usd=info["cost"],
                )
                for mid, info in data["models"].items()
            ]
            summaries.append(
                ProjectSummary(
                    project_path=directory,
                    project_name=Path(directory).name,
                    models_used=models_used,
                    total_cost_usd=data["total_cost"],
                    total_tokens=data["total_tokens"],
                    sessions=data["sessions"],
                    first_used=data["first_used"],
                    last_used=data["last_used"],
                )
            )
        return summaries

    async def fetch(self) -> UsageData:
        if not self.is_available():
            return UsageData(
                provider=self.name,
                error="Not configured — OpenCode DB not found",
                fetched_at=datetime.now(timezone.utc),
            )

        rows = self._query_sessions()
        model_agg: dict[str, dict] = defaultdict(
            lambda: {
                "input": 0,
                "output": 0,
                "cache_read": 0,
                "cache_write": 0,
                "reasoning": 0,
                "cost": 0.0,
                "provider": "opencode",
            }
        )
        total_cost = 0.0

        for row in rows:
            model_id = _parse_model_id(row["model"])
            provider_id = _parse_provider_id(row["model"])
            cost = float(row["cost"] or 0)
            total_cost += cost
            m = model_agg[model_id]
            m["input"] += int(row["tokens_input"] or 0)
            m["output"] += int(row["tokens_output"] or 0)
            m["cache_read"] += int(row["tokens_cache_read"] or 0)
            m["cache_write"] += int(row["tokens_cache_write"] or 0)
            m["reasoning"] += int(row["tokens_reasoning"] or 0)
            m["cost"] += cost
            m["provider"] = provider_id

        model_usage = [
            ModelUsage(
                model_id=mid,
                provider=info["provider"],
                input_tokens=info["input"],
                output_tokens=info["output"],
                cache_read_tokens=info["cache_read"],
                cache_write_tokens=info["cache_write"],
                reasoning_tokens=info["reasoning"],
                total_tokens=info["input"] + info["output"],
                cost_usd=info["cost"] if info["cost"] > 0 else None,
                computed_cost_usd=compute_cost(
                    mid,
                    info["provider"],
                    info["input"],
                    info["output"],
                    info["cache_read"],
                    info["cache_write"],
                    info["reasoning"],
                )
                if info["cost"] == 0
                else None,
            )
            for mid, info in sorted(model_agg.items(), key=lambda x: x[1]["cost"], reverse=True)
        ]

        return UsageData(
            provider=self.name,
            plan="Local DB",
            model_usage=model_usage,
            spend={"total": total_cost, "sessions": len(rows)},
            fetched_at=datetime.now(timezone.utc),
        )
