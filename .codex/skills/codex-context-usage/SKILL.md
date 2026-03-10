---
name: codex-context-usage
description: Machine-readable Codex token and context usage for Codex CLI workflows and watcher automation. Use when Codex needs to inspect `input_tokens`, `cached_input_tokens`, or `output_tokens`; estimate proximity to a handoff or compaction threshold; check usage for a fresh or resumed session with `codex exec --json`; or build a watcher around `codex exec` or `codex app-server`. If duplicate copies of this skill appear across `repo` and `user` scopes, treat them as the same skill and use only one copy.
---

# Codex Context Usage

Use `codex exec --json` as the default machine-readable path. Read `turn.completed.usage.input_tokens` as the primary threshold signal. Do not add `cached_input_tokens` to it.

## Quick Start

Fresh turn:

```powershell
codex exec --json --skip-git-repo-check --ephemeral "Reply with exactly: hello"
```

Resume the latest saved session:

```powershell
codex exec resume --last --json "ping"
```

Use the bundled wrapper when you need a single JSON result or an exit code for a watcher:

```powershell
python scripts/get_usage.py --resume-last --threshold 120000 "ping"
```

## Read These Fields

Wait for `{"type":"turn.completed","usage":...}` and extract:

- `usage.input_tokens`: primary threshold signal
- `usage.cached_input_tokens`: informational cached portion of input
- `usage.output_tokens`: generated output tokens

## Rules

- Use `input_tokens` for safety thresholds and handoff decisions.
- Ignore `/statusline` and `/status` for automation.
- Treat non-JSON lines as noise or warnings and keep parsing until `turn.completed`.
- Keep a safety margin below the configured compact point instead of waiting for the exact limit.
- Prefer `codex app-server` only when you already have a persistent external orchestrator.
- If this skill is listed more than once because both `repo` and `user` copies are available, treat that as normal duplication and run only one copy of the workflow or script.

## Bundled Script

Use `scripts/get_usage.py` when you need a simple watcher-friendly wrapper.

Examples:

```powershell
python scripts/get_usage.py --ephemeral -- "Reply with exactly: hello"
python scripts/get_usage.py --resume-last --threshold 120000 "status ping"
python scripts/get_usage.py --session-id 019cd964-2560-7b80-868b-78efe3cbbc60 --threshold 120000 "continue"
```

Behavior:

- prints one JSON object with `usage`
- includes `threshold` details when `--threshold` is set
- exits with code `2` when the threshold is crossed
- exits with code `1` if Codex fails or no `turn.completed` event arrives

For watcher flows, trigger handoff before the compact threshold and reload your handoff file after restart or resume.
