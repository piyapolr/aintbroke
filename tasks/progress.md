# aintbroke — Progress Log

## Status: Phase 1 — Complete ✓ | Phase 2 — Next

### 2026-06-16 — Initial Design

- [x] Researched CodexBar (53+ providers, Swift, macOS only)
- [x] Identified scope: 8 core providers, TUI, Python/Textual
- [x] Researched all 8 provider APIs and auth methods
- [x] Designed data models, Worth Ratio, project summary, history
- [x] Chose auth strategy: env vars + existing CLI credential files
- [x] Planned 5 implementation phases
- [x] Created SPEC.md, tasks/plan.md, tasks/todo.md, tasks/progress.md
- [x] Created project scaffold (pyproject.toml, .gitignore, LICENSE, __init__.py)

### Phase 1 — Complete ✓

- [x] Project scaffold created
- [x] `models.py` — all dataclasses (QuotaWindow, CreditBalance, ModelUsage, ProjectSummary, WorthRatio, UsageData, UsageSnapshot)
- [x] `config.py` — TOML config loading, env var fallbacks, budget settings
- [x] `providers/base.py` — Provider protocol (async fetch, is_available)
- [x] `providers/deepseek.py` — DeepSeek balance API
- [x] `providers/openrouter.py` — OpenRouter credits + key API
- [x] `providers/openai.py` — OpenAI Admin API (costs + per-model usage)
- [x] `display.py` — Rich table/panel with color-coded usage bars
- [x] `cli.py` — Click CLI with `check` command, `--format json`, `--provider` filter
- [x] `__main__.py` — entry point
- [x] `README.md` — minimal quickstart
- [x] `git init` + first commit
- [x] Verified: `python -m aintbroke check` runs successfully

### Phase 2 — Not Started
- [ ] `utils.py` — OAuth token refresh, JWT decode, time formatting
- [ ] `providers/claude.py` — OAuth + Admin API
- [ ] `providers/codex.py` — OAuth + JSON-RPC
- [ ] `providers/gemini.py` — Gemini CLI OAuth + quota API
- [ ] `providers/grok.py` — Auth.json + billing JSON-RPC
- [ ] Register Phase 2 providers in `providers/__init__.py`

### Phase 3 — Not Started
- [ ] All Phase 3 tasks pending

### Phase 4 — Not Started
- [ ] All Phase 4 tasks pending

### Phase 5 — Not Started
- [ ] All Phase 5 tasks pending