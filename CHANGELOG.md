# Changelog

## [0.1.0] - 2026-06-16

### Added

- One-shot CLI (`aintbroke check`) with Rich status table and JSON output
- Live Textual dashboard (`aintbroke watch`) with provider tabs and auto-refresh
- 8 providers: Claude, OpenAI, Codex, Gemini, OpenRouter, DeepSeek, OpenCode, Grok
- Cost efficiency view (`aintbroke cost`) with worth ratio calculator
- Project summary (`aintbroke projects`) from OpenCode SQLite DB
- Per-model usage breakdown (`aintbroke models`)
- 90-day history with sparklines (`aintbroke history`)
- Config management (`aintbroke config`)
- Local snapshot accumulation and API backfill
- Provider setup guide (`docs/PROVIDERS.md`)

### Technical

- Python 3.10+ with Textual, httpx, click, rich, pyjwt
- GitHub Actions CI (ruff, mypy, pytest)
- PyPI publish workflow on release