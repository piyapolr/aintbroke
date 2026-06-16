"""CLI tests with Click test runner."""

from __future__ import annotations

import json

from click.testing import CliRunner

from aintbroke.cli import cli


def test_cli_check_json(monkeypatch) -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["check", "--format", "json"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert isinstance(data, list)
    assert any(item["provider"] == "deepseek" for item in data)


def test_cli_config_show() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["config", "show"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert "providers" in data
    assert "claude" in data["providers"]


def test_cli_config_default_shows_config() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["config"])
    assert result.exit_code == 0
    data = json.loads(result.output)
    assert "providers" in data


def test_cli_config_set_budget(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("aintbroke.config.DEFAULT_CONFIG_PATH", config_path)
    runner = CliRunner()
    result = runner.invoke(cli, ["config", "set-budget", "grok", "30"])
    assert result.exit_code == 0
    assert "30" in result.output
    assert "budget_monthly = 30.00" in config_path.read_text()


def test_cli_config_enable_disable(tmp_path, monkeypatch) -> None:
    config_path = tmp_path / "config.toml"
    monkeypatch.setattr("aintbroke.config.DEFAULT_CONFIG_PATH", config_path)
    runner = CliRunner()
    runner.invoke(cli, ["config", "disable", "gemini"])
    runner.invoke(cli, ["config", "enable", "gemini"])
    text = config_path.read_text()
    assert "enabled = true" in text


def test_cli_unknown_provider() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["check", "--provider", "nonexistent"])
    assert result.exit_code != 0
