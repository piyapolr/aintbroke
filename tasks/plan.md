# aintbroke — Implementation Plan

## Phase 1 — Foundation + Simple Providers (MVP)

**Goal**: One-shot CLI showing DeepSeek, OpenRouter, and OpenAI status in a Rich table.

1. **Project scaffold**
   - Create `~/Projects/aintbroke/` directory structure
   - `pyproject.toml` with deps (textual, httpx, click, rich, pyjwt, tomli)
   - `aintbroke/__init__.py`, `__main__.py`
   - `.gitignore`, `LICENSE` (MIT)

2. **`models.py`** — All dataclasses
   - QuotaWindow, CreditBalance, ModelUsage, ProjectSummary, WorthRatio, UsageData, UsageSnapshot

3. **`config.py`** — Config loading
   - Read `~/.config/aintbroke/config.toml`
   - Fallback to env vars for API keys
   - Budget settings per provider

4. **`providers/base.py`** — Provider protocol
   - `async def fetch(self) -> UsageData`
   - `def is_available(self) -> bool`  (check if creds exist)
   - Register providers via `__init__.py`

5. **DeepSeek provider** (`providers/deepseek.py`)
   - `DEEPSEEK_API_KEY` env → `GET https://api.deepseek.com/user/balance`
   - Returns CreditBalance (total, granted, paid)

6. **OpenRouter provider** (`providers/openrouter.py`)
   - `OPENROUTER_API_KEY` env → `GET /api/v1/credits` + `GET /api/v1/key`
   - Returns CreditBalance + key rate limit info

7. **OpenAI provider** (`providers/openai.py`)
   - `OPENAI_ADMIN_KEY` or `OPENAI_API_KEY` env
   - Admin API: `GET /v1/organization/costs` (spend) + `GET /v1/organization/usage/completions` (per-model tokens)
   - Legacy: `GET /v1/dashboard/billing/credit_grants` (balance)

8. **`display.py`** — Rich table rendering
   - Provider status table (one-shot mode)
   - Usage bars with color thresholds (green < 50%, yellow < 80%, red >= 80%)

9. **`cli.py`** — Click CLI
   - `aintbroke` / `aintbroke check` → fetch all enabled providers, print Rich table
   - `--format json` flag
   - `--provider <name>` filter

10. **`__main__.py`** — Entry point

## Phase 2 — CLI Credential Reuse

**Goal**: Add providers that read local CLI credential files + OAuth token refresh.

11. **`utils.py`** — Token refresh + time formatting
    - Generic OAuth token refresh (exchange refresh_token using client_id/secret)
    - JWT decode for token expiry checking
    - Human-readable time formatting ("2h 15m", "4d 8h")

12. **Claude provider** (`providers/claude.py`)
    - Auth chain: Admin API key → OAuth token from `~/.claude/.credentials.json`
    - Admin API: `GET /v1/organizations/cost_report` + `GET /v1/organizations/usage_report/messages`
    - OAuth: `GET https://api.anthropic.com/api/oauth/usage` (session %, weekly %)
    - Token refresh for OAuth credentials

13. **Codex provider** (`providers/codex.py`)
    - Auth: `~/.codex/auth.json` (OAuth token)
    - If `codex` CLI is available, try JSON-RPC: `codex app-server` → `account/read` + `account/rateLimits/read`
    - Otherwise: `GET https://chatgpt.com/backend-api/wham/usage`

14. **Gemini provider** (`providers/gemini.py`)
    - Read `~/.gemini/oauth_creds.json` + `~/.gemini/settings.json`
    - Extract OAuth client ID/secret from `gemini` binary's `oauth2.js`
    - Refresh token via `https://oauth2.googleapis.com/token`
    - `POST https://cloudcode-pa.googleapis.com/v1internal:retrieveUserQuota`
    - `POST https://cloudcode-pa.googleapis.com/v1internal:loadCodeAssist` (tier detection)

15. **Grok provider** (`providers/grok.py`)
    - Auth: `~/.grok/auth.json` (OAuth) or `XAI_API_KEY` env
    - For `XAI_API_KEY`: `GET https://api.x.ai/v1/api-key` (key introspection)
    - For OAuth: billing JSON-RPC via `grok agent stdio` → `x.ai/billing`
    - Returns monthly limit %, billing cycle, usage

## Phase 3 — OpenCode Integration + Cost Tracking

**Goal**: Project summary, per-model cost, and worth ratio.

16. **OpenCode provider** (`providers/opencode.py`)
    - Read `~/.local/share/opencode/opencode.db` (SQLite, no HTTP)
    - Query `session` table: per-session model, tokens, cost
    - Aggregate per-model and per-project

17. **`db.py`** — Local SQLite manager
    - Create `~/.local/share/aintbroke/aintbroke.db`
    - Schema: `snapshots` table, `model_usage_daily` table
    - Save snapshot on every `check` / `watch` tick
    - Query history by date range

18. **`pricing.py`** — Model pricing table
    - Hardcoded default pricing (per 1M tokens)
    - Override in user config
    - `compute_cost(tokens, model_id) -> float` calculator
    - Support for input, output, cache_read, cache_write, reasoning token pricing

19. **`cost.py`** — Worth ratio calculator
    - `calculate_worth_ratio(provider, usage_data) -> WorthRatio`
    - Budget from config (`budget_monthly`)
    - Pay-per-use providers show "N/A"
    - Label: >1.5 = "GREAT DEAL", 1.0-1.5 = "Good", 0.5-1.0 = "Underutilized", <0.5 = "Wasteful"

20. **`cli.py` additions**
    - `aintbroke cost` — worth ratio view with per-model breakdown
    - `aintbroke projects` — project summary table
    - `aintbroke models` — per-model usage across all sources

## Phase 4 — Dashboard + History

**Goal**: Live TUI dashboard + 3-month history charts.

21. **`app.py`** — Textual dashboard
    - Header: "aintbroke" + refresh indicator
    - Provider tabs (numbered 1-8)
    - Per-tab: quota bars, reset countdowns, cost panel
    - Auto-refresh on configurable interval (default 120s)
    - Keybindings: `r` refresh, `←/→` switch provider, `1-8` jump, `q` quit

22. **History views**
    - `aintbroke history` — 90-day trends with ASCII sparklines
    - `--days`, `--provider` flags
    - Backfill for OpenAI (Admin API `start_time`/`end_time` params)
    - Backfill for Claude Admin API (cost_report date ranges)
    - Backfill for OpenCode (full DB history)

23. **Config commands**
    - `aintbroke config` — show current config
    - `aintbroke config set-budget <provider> <amount> --monthly`
    - `aintbroke config enable <provider>`
    - `aintbroke config disable <provider>`

## Phase 5 — Polish + Release

24. **Error handling**
    - Rate limits: show "rate limited" with retry-after hint
    - Expired tokens: show "token expired" with refresh instructions
    - Offline: show last-known snapshot with "stale" indicator
    - Missing credentials: show "not configured" with setup instructions

25. **JSON output mode** (`--format json`)
    - Structured JSON for all commands
    - Suitable for scripting / piping to jq

26. **Tests + CI**
    - Unit tests for each provider (mocked HTTP)
    - Integration tests for config loading
    - CLI tests with Click test runner
    - GitHub Actions: lint (ruff), typecheck (mypy), test (pytest)

27. **Documentation**
    - README with install + quickstart
    - Provider setup guide (where to find API keys, which env vars to set)
    - Contributing guide (how to add a new provider)

28. **PyPI package publish**
    - Build and publish to PyPI
    - GitHub release with changelog