# aintbroke

**Are we AI-broke yet?** — A lightweight terminal UI to track AI coding provider usage, costs, and worth ratio.

CodexBar reimagined for the terminal: simpler, cross-platform, no browser cookie scraping.

## Install

```bash
pip install aintbroke
```

Or from source:

```bash
git clone https://github.com/your-org/aintbroke.git
cd aintbroke
pip install -e ".[dev]"
```

Requires Python 3.10+.

## Quick Start

```bash
# One-shot status table (all providers)
aintbroke check

# Live dashboard with auto-refresh
aintbroke watch

# Cost efficiency / worth ratio
aintbroke cost

# Project-level usage (OpenCode DB)
aintbroke projects

# Per-model breakdown
aintbroke models

# 90-day history trends
aintbroke history
```

### JSON output (for scripts)

```bash
aintbroke check --format json
aintbroke check --format json --provider claude
aintbroke cost --format json
```

## Supported Providers

| Provider | Auth | Data |
|----------|------|------|
| Claude | `~/.claude/.credentials.json` or `ANTHROPIC_ADMIN_KEY` | Session/weekly %, spend, per-model tokens |
| OpenAI | `OPENAI_ADMIN_KEY` or `OPENAI_API_KEY` | Per-model spend, 7d/30d costs |
| Codex | `~/.codex/auth.json` | Session/weekly rate windows, credits |
| Gemini | `~/.gemini/oauth_creds.json` | Per-model quota %, tier |
| OpenRouter | `OPENROUTER_API_KEY` | Credit balance, daily/weekly/monthly spend |
| DeepSeek | `DEEPSEEK_API_KEY` | Balance (total/granted/paid) |
| OpenCode | `~/.local/share/opencode/opencode.db` | Per-project tokens & cost |
| Grok | `~/.grok/auth.json` or `XAI_API_KEY` | Monthly limit %, billing cycle |

See [docs/PROVIDERS.md](docs/PROVIDERS.md) for setup instructions per provider.

## Configuration

Config file: `~/.config/aintbroke/config.toml`

```bash
aintbroke config show
aintbroke config set-budget claude 100 --monthly
aintbroke config enable openai
aintbroke config disable gemini
```

## Worth Ratio

Answers: *"Am I getting my money's worth?"*

```bash
aintbroke cost
```

Compares subscription budget (`budget_monthly` in config) against consumed value at API rates.

| Ratio | Label |
|-------|-------|
| > 1.5 | GREAT DEAL |
| 1.0 – 1.5 | Good |
| 0.5 – 1.0 | Underutilized |
| < 0.5 | Wasteful |

## Development

```bash
pip install -e ".[dev]"
ruff check aintbroke/ tests/
mypy aintbroke/ --ignore-missing-imports
pytest tests/ -v
```

## License

MIT