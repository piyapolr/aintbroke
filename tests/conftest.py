"""Shared test fixtures."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def tmp_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point config loading at a temporary directory."""
    config_dir = tmp_path / "config" / "aintbroke"
    config_dir.mkdir(parents=True)
    config_file = config_dir / "config.toml"
    monkeypatch.setenv("HOME", str(tmp_path))
    return config_file


@pytest.fixture
def tmp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point aintbroke DB at a temporary path."""
    db_dir = tmp_path / ".local" / "share" / "aintbroke"
    db_dir.mkdir(parents=True)
    db_path = db_dir / "aintbroke.db"
    monkeypatch.setattr("aintbroke.db.DB_PATH", db_path)
    return db_path


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Clear provider API keys during tests."""
    for key in (
        "ANTHROPIC_ADMIN_KEY",
        "OPENAI_ADMIN_KEY",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "DEEPSEEK_API_KEY",
        "XAI_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)
