# aintbroke — Progress Log

## Status: Phase 2 — Complete ✓ | Phase 3 — Next

### 2026-06-16 — Initial Design

- [x] Researched CodexBar (53+ providers, Swift, macOS only)
- [x] Identified scope: 8 core providers, TUI, Python/Textual
- [x] Researched all 8 provider APIs and auth methods
- [x] Designed data models, Worth Ratio, project summary, history
- [x] Chose auth strategy: env vars + existing CLI credential files
- [x] Planned 5 implementation phases
- [x] Created SPEC.md, tasks/plan.md, tasks/todo.md, tasks/progress.md

### Phase 1 — Complete ✓

- [x] Project scaffold (pyproject.toml, .gitignore, LICENSE, README.md)
- [x] `models.py` — all dataclasses
- [x] `config.py` — TOML config loading, env var fallbacks, budget settings
- [x] `providers/base.py` — Provider protocol
- [x] `providers/deepseek.py`, `openrouter.py`, `openai.py`
- [x] `display.py` — Rich table with color-coded usage bars
- [x] `cli.py` + `__main__.py` — Click CLI with `--format json`, `--provider`
- [x] Verified: `python -m aintbroke check` runs successfully
- [x] Git init + first commit

### Phase 2 — Complete ✓

- [x] `utils.py` — OAuth token refresh, JWT decode, time formatting
- [x] `providers/claude.py` — OAuth (`~/.claude/.credentials.json`) + Admin API
- [x] `providers/codex.py` — OAuth (`~/.codex/auth.json`) + JSON-RPC + wham/usage fallback
- [x] `providers/gemini.py` — Gemini CLI OAuth + quota API with token refresh
- [x] `providers/grok.py` — `~/.grok/auth.json` + billing JSON-RPC (identity fallback)
- [x] Registered all Phase 2 providers in `providers/__init__.py`
- [x] Verified live: Codex session %, Gemini per-model quotas, Grok identity

### Phase 3 — Not Started
- [ ] `providers/opencode.py` — SQLite DB reader
- [ ] `db.py` — Local SQLite snapshots + model_usage_daily
- [ ] `pricing.py` — Model pricing table + cost calculator
- [ ] `cost.py` — Worth ratio calculator
- [ ] CLI commands: `cost`, `projects`, `models`

### Phase 4 — Not Started
- [ ] `app.py` — Textual TUI dashboard
- [ ] `aintbroke watch`, `history`, config commands

### Phase 5 — Not Started
- [ ] Error handling polish, tests, CI, docs, PyPI publish