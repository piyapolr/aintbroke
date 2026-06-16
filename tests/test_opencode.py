"""Unit tests for OpenCode provider."""

from __future__ import annotations

import json
import sqlite3

import pytest

from aintbroke.providers import opencode as opencode_mod
from aintbroke.providers.opencode import OpenCodeProvider


@pytest.fixture
def opencode_db(tmp_path, monkeypatch):
    db_path = tmp_path / "opencode.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        CREATE TABLE session (
            id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            slug TEXT NOT NULL,
            directory TEXT NOT NULL,
            title TEXT NOT NULL,
            version TEXT NOT NULL,
            time_created INTEGER NOT NULL,
            time_updated INTEGER NOT NULL,
            model TEXT,
            cost REAL DEFAULT 0,
            tokens_input INTEGER DEFAULT 0,
            tokens_output INTEGER DEFAULT 0,
            tokens_reasoning INTEGER DEFAULT 0,
            tokens_cache_read INTEGER DEFAULT 0,
            tokens_cache_write INTEGER DEFAULT 0,
            time_archived INTEGER
        )
        """
    )
    model = json.dumps({"id": "test-model", "providerID": "opencode"})
    conn.execute(
        """
        INSERT INTO session
            (id, project_id, slug, directory, title, version,
             time_created, time_updated, model, cost, tokens_input, tokens_output)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "ses_1",
            "proj_1",
            "test",
            "/tmp/myproject",
            "Test",
            "1.0",
            1700000000000,
            1700000000000,
            model,
            1.50,
            1000,
            500,
        ),
    )
    conn.commit()
    conn.close()
    monkeypatch.setattr(opencode_mod, "OPENCODE_DB_PATH", db_path)
    return db_path


@pytest.mark.asyncio
async def test_opencode_fetch(opencode_db) -> None:
    provider = OpenCodeProvider()
    data = await provider.fetch()
    assert data.error is None
    assert data.model_usage is not None
    assert len(data.model_usage) == 1
    assert data.model_usage[0].model_id == "test-model"
    assert data.spend is not None
    assert data.spend["total"] == 1.5


def test_opencode_project_summaries(opencode_db) -> None:
    provider = OpenCodeProvider()
    summaries = provider.get_project_summaries()
    assert len(summaries) == 1
    assert summaries[0].project_path == "/tmp/myproject"
    assert summaries[0].total_cost_usd == 1.5
