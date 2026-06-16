# aintbroke — Todo List

## Phase 1 — Foundation + Simple Providers (MVP)

- [x] Create project scaffold (`pyproject.toml`, dir structure, `.gitignore`, `LICENSE`)
- [x] Implement `models.py` — all dataclasses (QuotaWindow, CreditBalance, ModelUsage, ProjectSummary, WorthRatio, UsageData, UsageSnapshot)
- [x] Implement `config.py` — TOML config loading + env var fallbacks + budget settings
- [x] Implement `providers/base.py` — Provider protocol (`fetch`, `is_available`)
- [x] Implement `providers/deepseek.py` — DeepSeek balance API
- [x] Implement `providers/openrouter.py` — OpenRouter credits + key API
- [x] Implement `providers/openai.py` — OpenAI Admin API (costs + per-model usage)
- [x] Implement `display.py` — Rich table/panel rendering with color bars
- [x] Implement `cli.py` — Click CLI with `check` command + `--format` flag
- [x] Implement `__main__.py` — entry point
- [x] Initial `git init` and first commit

## Phase 2 — CLI Credential Reuse

- [x] Implement `utils.py` — OAuth token refresh, JWT decode, time formatting
- [x] Implement `providers/claude.py` — OAuth + Admin API with token refresh
- [x] Implement `providers/codex.py` — OAuth + JSON-RPC fallback
- [x] Implement `providers/gemini.py` — Gemini CLI OAuth + quota API
- [x] Implement `providers/grok.py` — Auth.json + billing JSON-RPC
- [x] Register Phase 2 providers in `providers/__init__.py`

## Phase 3 — OpenCode Integration + Cost Tracking

- [ ] Implement `providers/opencode.py` — SQLite DB reader
- [ ] Implement `db.py` — Local SQLite for snapshots + model_usage_daily
- [ ] Implement `pricing.py` — Model pricing table + cost calculator
- [ ] Implement `cost.py` — Worth ratio calculator
- [ ] Add `aintbroke cost` command to CLI
- [ ] Add `aintbroke projects` command to CLI
- [ ] Add `aintbroke models` command to CLI
- [ ] Register OpenCode provider in `providers/__init__.py`

## Phase 4 — Dashboard + History

- [ ] Implement `app.py` — Textual TUI dashboard
- [ ] Add `aintbroke watch` command for persistent dashboard
- [ ] Implement history views with ASCII sparklines
- [ ] Implement 90-day backfill for OpenAI, Claude Admin, OpenCode
- [ ] Add `aintbroke history` command with `--days` and `--provider` flags
- [ ] Add config commands (`config set-budget`, `config enable`, `config disable`)

## Phase 5 — Polish + Release

- [ ] Error handling (rate limits, expired tokens, offline, missing creds)
- [ ] JSON output mode (`--format json`)
- [ ] Unit tests for each provider (mocked HTTP)
- [ ] Integration tests for config loading
- [ ] CLI tests with Click test runner
- [ ] GitHub Actions CI (ruff, mypy, pytest)
- [ ] README with install + quickstart
- [ ] Provider setup guide
- [ ] PyPI package publish