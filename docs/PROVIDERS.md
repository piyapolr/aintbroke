# Provider Setup Guide

aintbroke reads **local CLI credentials** and **environment variables** only. No browser cookies, no Keychain, no OAuth device flows.

## Claude

**Option A — CLI OAuth (usage %):**
```bash
# Authenticate with Claude Code CLI first
claude
# Credentials stored at ~/.claude/.credentials.json
```

**Option B — Admin API (spend + per-model tokens):**
```bash
export ANTHROPIC_ADMIN_KEY="sk-ant-admin..."
```

## OpenAI

```bash
# Admin API (recommended — per-model costs + usage)
export OPENAI_ADMIN_KEY="sk-..."

# Or standard API key (limited data)
export OPENAI_API_KEY="sk-..."
```

## Codex

```bash
# Authenticate with Codex CLI
codex
# Credentials at ~/.codex/auth.json
```

## Gemini

```bash
# Authenticate with Gemini CLI
gemini
# Credentials at ~/.gemini/oauth_creds.json
```

Supports `oauth-personal` auth only. API key and Vertex AI are not supported.

## OpenRouter

```bash
export OPENROUTER_API_KEY="sk-or-..."
```

## DeepSeek

```bash
export DEEPSEEK_API_KEY="sk-..."
```

## OpenCode

No configuration needed. Reads local SQLite DB:

```
~/.local/share/opencode/opencode.db
```

Install and use [OpenCode](https://github.com/opencode-ai/opencode) to populate session data.

## Grok

**Option A — CLI OAuth:**
```bash
grok login
# Credentials at ~/.grok/auth.json
```

**Option B — API key:**
```bash
export XAI_API_KEY="xai-..."
```

## Troubleshooting

| Error | Fix |
|-------|-----|
| `Not configured` | Set the env var or run the provider CLI to authenticate |
| `Token expired` | Re-run the provider CLI (`claude`, `gemini`, `grok login`) |
| `Rate limited` | Wait for the retry period shown in the message |
| `[stale] Showing last-known data` | Offline — displaying cached snapshot from last successful fetch |

Run `aintbroke check` regularly to build local history at `~/.local/share/aintbroke/aintbroke.db`.