# aintbroke — Todo List

## Phase 1 — Foundation + Simple Providers (MVP) ✓

- [x] All Phase 1 tasks complete

## Phase 2 — CLI Credential Reuse ✓

- [x] All Phase 2 tasks complete

## Phase 3 — OpenCode Integration + Cost Tracking ✓

- [x] All Phase 3 tasks complete

## Phase 4 — Dashboard + History ✓

- [x] Implement `app.py` — Textual TUI dashboard
- [x] Add `aintbroke watch` command for persistent dashboard
- [x] Implement history views with ASCII sparklines
- [x] Implement 90-day backfill for OpenAI, Claude Admin, OpenCode
- [x] Add `aintbroke history` command with `--days` and `--provider` flags
- [x] Add config commands (`config set-budget`, `config enable`, `config disable`)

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