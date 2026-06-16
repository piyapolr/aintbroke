# aintbroke — Progress Log

## Status: Phase 3 — Complete ✓ | Phase 4 — Next

### Phase 1 — Complete ✓
- [x] Foundation: models, config, provider protocol, display, CLI
- [x] API-key providers: DeepSeek, OpenRouter, OpenAI
- [x] Git init + first commit

### Phase 2 — Complete ✓
- [x] `utils.py` — OAuth token refresh, JWT decode, time formatting
- [x] CLI credential providers: Claude, Codex, Gemini, Grok
- [x] Verified live: Codex session %, Gemini per-model quotas

### Phase 3 — Complete ✓
- [x] `providers/opencode.py` — reads `~/.local/share/opencode/opencode.db`
- [x] `db.py` — local snapshots + model_usage_daily at `~/.local/share/aintbroke/`
- [x] `pricing.py` + `pricing.toml` — per-model cost calculator
- [x] `cost.py` — worth ratio with GREAT DEAL / Good / Underutilized labels
- [x] CLI commands: `aintbroke cost`, `aintbroke projects`, `aintbroke models`
- [x] Snapshots saved on every `aintbroke check`
- [x] Verified: 14 OpenCode sessions, $12.99 total across 3 projects

### Phase 4 — Not Started
- [ ] `app.py` — Textual TUI dashboard (`aintbroke watch`)
- [ ] History views with ASCII sparklines + 90-day backfill
- [ ] Config commands (`config set-budget`, `enable`, `disable`)

### Phase 5 — Not Started
- [ ] Error handling polish, tests, CI, docs, PyPI publish