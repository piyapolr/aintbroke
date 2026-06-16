# aintbroke — Todo List

## Phase 1 — Foundation + Simple Providers (MVP) ✓

- [x] Create project scaffold (`pyproject.toml`, dir structure, `.gitignore`, `LICENSE`)
- [x] Implement `models.py` — all dataclasses
- [x] Implement `config.py` — TOML config loading + env var fallbacks + budget settings
- [x] Implement `providers/base.py` — Provider protocol
- [x] Implement `providers/deepseek.py`, `openrouter.py`, `openai.py`
- [x] Implement `display.py` — Rich table/panel rendering
- [x] Implement `cli.py` + `__main__.py`
- [x] Initial `git init` and first commit

## Phase 2 — CLI Credential Reuse ✓

- [x] Implement `utils.py` — OAuth token refresh, JWT decode, time formatting
- [x] Implement `providers/claude.py`, `codex.py`, `gemini.py`, `grok.py`
- [x] Register Phase 2 providers in `providers/__init__.py`

## Phase 3 — OpenCode Integration + Cost Tracking ✓

- [x] Implement `providers/opencode.py` — SQLite DB reader
- [x] Implement `db.py` — Local SQLite for snapshots + model_usage_daily
- [x] Implement `pricing.py` + `pricing.toml` — Model pricing table + cost calculator
- [x] Implement `cost.py` — Worth ratio calculator
- [x] Add `aintbroke cost` command to CLI
- [x] Add `aintbroke projects` command to CLI
- [x] Add `aintbroke models` command to CLI
- [x] Register OpenCode provider in `providers/__init__.py`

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