"""Integration tests for config loading."""

from __future__ import annotations

from pathlib import Path

from aintbroke.config import Config, ProviderConfig, load_config, save_config


def test_load_defaults_when_missing(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        "aintbroke.config.DEFAULT_CONFIG_PATH",
        tmp_path / "missing.toml",
    )
    cfg = load_config()
    assert cfg.get_provider("claude").enabled is True
    assert cfg.display.refresh_interval == 120


def test_save_and_load_roundtrip(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("aintbroke.config.DEFAULT_CONFIG_PATH", config_path)

    cfg = Config()
    cfg.providers["grok"] = ProviderConfig(enabled=True, budget_monthly=30.0)
    cfg.providers["claude"] = ProviderConfig(enabled=False)
    save_config(cfg)

    loaded = load_config()
    assert loaded.get_provider("grok").budget_monthly == 30.0
    assert loaded.get_provider("claude").enabled is False
    assert "budget_monthly = 30.00" in config_path.read_text()


def test_load_from_toml(tmp_path: Path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    config_path.write_text(
        """
[providers.openai]
enabled = true
budget_monthly = 20.00

[display]
refresh_interval = 60
currency = "USD"
"""
    )
    monkeypatch.setattr("aintbroke.config.DEFAULT_CONFIG_PATH", config_path)
    cfg = load_config()
    assert cfg.get_provider("openai").budget_monthly == 20.0
    assert cfg.display.refresh_interval == 60
