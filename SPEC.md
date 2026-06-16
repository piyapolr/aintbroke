# aintbroke — Specification

> "Are we AI-broke yet?" — A TUI to find out.

## Overview

**aintbroke** is a lightweight, cross-platform Python TUI that shows AI coding provider usage limits, per-model costs, project-level summary, and a "worth ratio" (value extracted vs. money paid). It's CodexBar reimagined for the terminal — simpler, zero-GUI, no browser cookie scraping, no Keychain.

## Principles

1. **Minimal deps** — Textual + httpx + rich + pyjwt + tomli. Total: 5 packages (3 bundled with textual).
2. **Privacy-first** — Reads local files and API keys only. No browser cookie scraping, no Keychain, no OAuth flows (we reuse existing CLI credentials).
3. **Fast** — One-shot mode exits in <2s. Dashboard auto-refreshes on interval.
4. **Extensible** — Adding a provider is one Python file implementing the `Provider` protocol.
5. **Historical** — Snapshots accumulate locally; providers with history APIs get 90-day backfill on first run.

## Supported Providers (8)

| # | Provider | Auth Source | Data Available |
|---|----------|------------|----------------|
| 1 | Claude | `~/.claude/.credentials.json` (OAuth) or `ANTHROPIC_ADMIN_KEY` env | Session %, weekly %, model-tier windows, reset countdown; Admin API: per-day spend & message counts |
| 2 | OpenAI | `OPENAI_ADMIN_KEY` or `OPENAI_API_KEY` env | Per-model token counts & spend via `/v1/organization/costs` + `/v1/organization/usage/completions`; legacy credit balance |
| 3 | Codex | `~/.codex/auth.json` (OAuth) or `codex app-server` JSON-RPC | Session + weekly rate windows, credits balance, model-specific limits |
| 4 | Gemini | `~/.gemini/oauth_creds.json` (Gemini CLI credentials) | Quota remaining % per model bucket, reset times, tier (Free/Paid/Workspace) |
| 5 | OpenRouter | `OPENROUTER_API_KEY` env | Credit balance ($), daily/weekly/monthly spend, per-key rate limits |
| 6 | DeepSeek | `DEEPSEEK_API_KEY` env | Balance (total, granted, paid), availability status |
| 7 | OpenCode | `~/.local/share/opencode/opencode.db` (SQLite, no API) | Per-model tokens & cost, per-project aggregation, session history |
| 8 | Grok | `~/.grok/auth.json` or `XAI_API_KEY` env | Monthly limit %, billing cycle, usage to date, team info |

## Two Run Modes

### One-shot (`aintbroke` or `aintbroke check`)
Prints a Rich table/panel to stdout and exits. Suitable for scripts, tmux status lines, CI.

```
┌──────────────────────────────────────────────────────────┐
│              aintbroke — AI Usage Status                 │
├──────────┬──────────┬───────────┬────────────────────────┤
│ Provider │ Usage    │ Quota     │ Resets In              │
├──────────┼──────────┼───────────┼────────────────────────┤
│ Claude   │ █████░░░ │ Session   │ 2h 15m                 │
│          │ ████░░░░ │ Weekly    │ 4d 8h                  │
│ OpenAI   │ —        │ $12.50/7d │ —                      │
│ Codex    │ ██████░░ │ Session   │ 47m                    │
│ Gemini   │ ███░░░░░ │ Pro       │ 6h 30m                 │
│ OpenRouter│ —       │ $8.42 bal │ —                      │
│ DeepSeek │ —        │ $5.00 bal │ —                      │
│ OpenCode │ —        │ Local DB  │ —                      │
│ Grok     │ ████░░░░ │ Monthly   │ 18d 4h                 │
└──────────┴──────────┴───────────┴────────────────────────┘
```

### Dashboard (`aintbroke watch`)
Full Textual TUI with:
- Provider tabs — one per provider, keyboard-navigable (`1`-`8`)
- Live progress bars — quota windows auto-refresh
- Countdowns — "Resets in Xh Ym" updating in real time
- Cost panel — per-model breakdown + worth ratio
- Keybindings: `r` refresh, `←/→` switch provider, `q` quit

## Cost Efficiency (Worth Ratio)

Answers: *"Am I getting my money's worth?"*

```
aintbroke cost
```

Shows:
- **What you paid**: Subscription/budget (from config `budget_monthly`)
- **What you used**: Token consumption valued at API rates
- **Worth ratio**: `used_value / paid_amount`
  - `> 1.0` = great deal (extracting more value than you pay)
  - `< 1.0` = underutilizing your subscription
- **Per-model breakdown**: Which models consume the most cost

### Worth Ratio Labels

| Ratio | Label | Meaning |
|-------|-------|---------|
| > 1.5 | GREAT DEAL | Getting far more value than you pay |
| 1.0 – 1.5 | Good | Getting solid value from your subscription |
| 0.5 – 1.0 | Underutilized | Not using your subscription fully |
| < 0.5 | Wasteful | Barely using what you pay for |
| N/A | Pay per use | Not applicable for pay-as-you-go providers |

### Pricing Table

Built into `aintbroke/pricing.toml`, overridable in user config. Rates in USD per 1M tokens.

```toml
[claude]
"claude-opus-4.5" = { input = 5.00, output = 25.00, cache_read = 0.50, cache_write = 6.25 }
"claude-sonnet-4.5" = { input = 3.00, output = 15.00, cache_read = 0.30, cache_write = 3.75 }
"claude-haiku-4.5" = { input = 1.00, output = 5.00, cache_read = 0.10, cache_write = 1.25 }

[openai]
"gpt-5.5" = { input = 5.00, output = 30.00, cache_read = 0.50 }
"gpt-5.4" = { input = 2.50, output = 15.00, cache_read = 0.25 }
"gpt-5.4-mini" = { input = 0.75, output = 4.50, cache_read = 0.075 }

[xai]
"grok-4.3" = { input = 1.25, output = 2.50 }

[gemini]
"gemini-2.5-pro" = { input = 1.25, output = 10.00, cache_read = 0.13 }
"gemini-2.5-flash" = { input = 0.30, output = 2.50, cache_read = 0.03 }

[deepseek]
"deepseek-v4-flash" = { input = 0.14, output = 0.28, cache_read = 0.0028 }
"deepseek-v4-pro" = { input = 0.435, output = 0.87, cache_read = 0.003625 }

[openrouter]
# OpenRouter returns cost directly in API responses, no model pricing needed
```

### Data Sources for Per-Model Cost

| Provider | Per-Model Tokens | Per-Model Cost | How We Get It |
|----------|:---:|:---:|---|
| OpenCode | Yes | Yes (pre-calculated) | SQLite `session` table |
| OpenAI | Yes (Usage API) | Computed from tokens × pricing | Admin API `group_by=model` |
| Claude Admin | Yes (usage_report) | Computed from tokens × pricing | Admin API |
| Others | No API | N/A | Local accumulation only |

## Project Summary

Aggregates OpenCode DB data per project directory:

```
aintbroke projects
```

```
┌─ aintbroke — Project Usage ────────────────────────────────┐
│                                                            │
│  Project                Sessions  Models  Tokens     Cost   │
│  ──────────────────────────────────────────────────────    │
│  ~/Projects/aintbroke       8     3      2.1M     $14.20  │
│  ~/Projects/webapp         12     2      8.4M     $42.80  │
│  ~/Projects/api-refactor    4     1      1.2M      $3.10  │
│  ──────────────────────────────────────────────────────    │
│  TOTAL                     24     5     11.7M     $60.10  │
│                                                            │
│  Top model: claude-opus-4.5 ($37.20, 62.1%)                │
│  Cheapest project: api-refactor ($3.10)                    │
│  Most expensive: webapp ($42.80)                           │
└────────────────────────────────────────────────────────────┘
```

## History (3-Month Lookback)

```
aintbroke history
aintbroke history --days 90
aintbroke history --provider claude
```

- **OpenAI, Claude Admin, OpenCode**: Backfill up to 90 days of historical data on first run via their APIs/database
- **All providers**: Local snapshots accumulate on every `aintbroke check` or `aintbroke watch` run, stored in `~/.local/share/aintbroke/aintbroke.db`
- **Providers without history APIs** (Codex, Gemini, DeepSeek, Grok): Show data from the day you started running aintbroke forward

```
┌─ aintbroke — History (Last 90 Days) ────────────────────┐
│                                                          │
│  OpenAI Spend ($USD)                                     │
│  Jun '26 ████████████████████████████░░░░  $45.20       │
│  May '26 █████████████████████████░░░░░░░░  $38.70       │
│  Apr '26 █████████████████░░░░░░░░░░░░░░░░░  $22.10       │
│                                                          │
│  Claude Usage Weekly % (OAuth)                           │
│  Jun 16 ▇▇▇▇▇▇▇▇  78%                                   │
│  Jun 09 ▇▇▇▇▇▇    52%                                   │
│  Jun 02 ▇▇▇▇       34%                                   │
│  May 26 ▇▇▇▇▇▇▇▇▇ 89%                                   │
│                                                          │
│  ⚠ Gemini, Codex, DeepSeek, Grok: No historical data     │
│  until local snapshots accumulate. Start running aintbroke │
│  regularly to build history.                              │
└──────────────────────────────────────────────────────────┘
```

Local DB schema:
- `snapshots` table: timestamp, provider, quota state JSON, credits JSON
- `model_usage_daily` table: date, provider, model_id, input_tokens, output_tokens, cache_read, cache_write, reasoning_tokens, cost_usd

## CLI Commands

```
aintbroke                              # One-shot status (all providers)
aintbroke check                        # Same as above
aintbroke watch                        # Persistent TUI dashboard
aintbroke cost                          # Cost efficiency view (worth ratio)
aintbroke projects                     # Project-level usage (OpenCode DB)
aintbroke models                       # Per-model usage breakdown
aintbroke history                      # 3-month trends
aintbroke history --days 30            # Last 30 days only
aintbroke history --provider claude    # Filter by provider
aintbroke config                       # Show current config
aintbroke config set-budget <provider> <amount> --monthly
aintbroke config enable <provider>
aintbroke config disable <provider>
aintbroke --format json                # JSON output for scripts
aintbroke --format json --provider claude  # JSON for one provider
```

## Config File

`~/.config/aintbroke/config.toml`

```toml
[providers.claude]
enabled = true
source = "auto"  # auto | cli | api_key
budget_monthly = 100.00

[providers.openai]
enabled = true
budget_monthly = 20.00

[providers.codex]
enabled = true

[providers.gemini]
enabled = true

[providers.openrouter]
enabled = true

[providers.deepseek]
enabled = true
budget_monthly = 5.00

[providers.opencode]
enabled = true

[providers.grok]
enabled = true
budget_monthly = 30.00

[display]
refresh_interval = 120
currency = "USD"

[pricing]
# Override default pricing if needed
# model_prices.claude.opus_4_5.input = 5.00
```

## Data Models

```python
@dataclass
class QuotaWindow:
    label: str              # "Session", "Weekly", "Monthly"
    used_percent: float     # 0.0 - 100.0
    reset_at: datetime | None
    limit: str | None       # "50 requests", "$100"

@dataclass
class CreditBalance:
    total: float
    granted: float | None
    paid: float | None
    currency: str = "USD"

@dataclass
class ModelUsage:
    model_id: str           # "claude-sonnet-4.5", "gpt-5.4"
    provider: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    reasoning_tokens: int = 0
    total_tokens: int = 0
    cost_usd: float | None           # Pre-calculated (OpenCode, OpenRouter)
    computed_cost_usd: float | None  # Calculated from tokens × pricing

@dataclass
class ProjectSummary:
    project_path: str
    project_name: str
    models_used: list[ModelUsage]
    total_cost_usd: float
    total_tokens: int
    sessions: int
    first_used: datetime | None
    last_used: datetime | None

@dataclass
class WorthRatio:
    paid_amount: float      # Subscription/budget cost
    used_value: float       # Consumed value at API rates
    ratio: float            # used_value / paid_amount
    label: str              # "GREAT DEAL", "Good", "Underutilized", "Wasteful"
    period: str             # "monthly", "weekly", "session"

@dataclass
class UsageData:
    provider: str
    identity: str | None    # email or account name
    plan: str | None         # "Pro", "Free", etc.
    windows: list[QuotaWindow]
    credits: CreditBalance | None
    model_usage: list[ModelUsage] | None
    spend: dict | None      # {"today": 1.23, "7d": 12.50, "30d": 45.00}
    fetched_at: datetime
    error: str | None

@dataclass
class UsageSnapshot:
    provider: str
    timestamp: datetime
    windows: list[QuotaWindow]
    credits: CreditBalance | None
    spend: dict | None
    model_usage: list[ModelUsage] | None
    raw_json: dict | None   # Stash raw response for future queries
```

## Architecture

```
aintbroke/
├── __main__.py          # CLI entry: `python -m aintbroke`
├── __init__.py
├── app.py               # Textual App (dashboard mode)
├── cli.py               # One-shot CLI (click + rich output)
├── config.py            # TOML config + budget + env var fallbacks
├── pricing.py           # Model pricing table + cost calculator
├── cost.py              # Worth ratio calculator
├── db.py                # Local SQLite: snapshots + model_usage_daily + backfill
├── providers/
│   ├── __init__.py       # Provider registry
│   ├── base.py          # Provider protocol (async fetch -> UsageData)
│   ├── claude.py         # OAuth + Admin API
│   ├── openai.py         # Admin API + Usage API (per-model tokens + 90-day backfill)
│   ├── codex.py          # OAuth + JSON-RPC
│   ├── gemini.py         # Gemini CLI OAuth + quota API
│   ├── openrouter.py    # API key → credits + key info
│   ├── deepseek.py      # API key → balance
│   ├── opencode.py      # SQLite DB reader (local file, no HTTP)
│   └── grok.py          # Auth.json + billing JSON-RPC
├── models.py            # All dataclasses
├── display.py           # Rich table/panel/sparkline rendering
└── utils.py             # Token refresh, time formatting, pricing loader
```

## Dependencies

```toml
[project]
name = "aintbroke"
requires-python = ">=3.10"
dependencies = [
    "textual>=3.0",
    "httpx>=0.27",
    "click>=8.0",
    "rich>=13.0",
    "pyjwt>=2.0",
    "tomli>=2.0;python_version<'3.11'",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-httpx>=0.30",
    "ruff>=0.5",
    "mypy>=1.10",
]
```

## Key Differences from CodexBar

| Aspect | CodexBar | aintbroke |
|--------|----------|-----------|
| Platform | macOS only | Any terminal (macOS/Linux/Windows) |
| Language | Swift (14.9k★) | Python |
| UI | macOS menu bar | Terminal TUI |
| Auth complexity | 5+ methods per provider | 2: env vars + existing CLI creds |
| Providers | 53+ | 8 core, extensible |
| Per-model cost | No | Yes (worth ratio + model breakdown) |
| Project summary | No | Yes (via OpenCode DB) |
| 3-month history | No | Yes (snapshots + API backfill) |
| Dependencies | Full Swift app | 5 Python packages |
| Install | `brew install --cask` | `pip install aintbroke` |

## Scope Exclusions

- Browser cookie scraping (no Keychain, no Safe Storage decryption)
- macOS-specific features (no menu bar, no widgets)
- OAuth device flow UI (reuse existing CLI auth only)
- Provider status/incident polling
- 53 providers (8 core; extensible via Provider protocol)
- Real-time streaming of usage changes