# ⬡ MultiClaude

**See how much your AI coding really costs.**

One command. Zero config. Instant clarity.

<p align="center">
  <img src="assets/screenshot.png" alt="MultiClaude screenshot" width="700">
</p>

## Why

Every developer using AI coding tools is spending money — but nobody has a dashboard for it.

MultiClaude reads your local Claude Code data and gives you instant visibility:

- **How much you're spending** — today, this week, this month, projected
- **Where the money goes** — per-project breakdown with visual bars
- **Spending trends** — heatmap + per-project sparklines
- **Smart insights** — model costs, weekday/weekend patterns, relatable comparisons
- **Budget tracking** — set a limit, see your progress

No API keys. No cloud. No config. Just run `multiclaude`.

## Install

```bash
pipx install multiclaude
```

Or with pip:

```bash
pip install multiclaude
```

## Usage

```bash
# Cost report (the screenshot above)
multiclaude

# Set a monthly budget
multiclaude --budget 500

# Filter by time range
multiclaude --since today
multiclaude --since 7d
multiclaude --since 2026-03-01

# Real-time live dashboard (TUI)
multiclaude --live

# Export shareable image
multiclaude --share

# README badge
multiclaude --badge

# Machine-readable JSON
multiclaude --json
```

## How It Works

Claude Code stores conversation data in `~/.claude/projects/`. MultiClaude parses these JSONL files, extracts token usage, and calculates costs using official pricing:

| Model | Input | Output |
|-------|-------|--------|
| Opus | $15/M | $75/M |
| Sonnet | $3/M | $15/M |
| Haiku | $0.80/M | $4/M |

All data stays on your machine. Nothing is sent anywhere.

## Roadmap

- [x] Per-project sparklines and trends
- [x] Smart insights (model costs, patterns)
- [x] Budget tracking (`--budget`)
- [x] Time range filtering (`--since`)
- [x] Shareable images (`--share`)
- [x] Calendar heatmap
- [ ] Cursor / Copilot / Windsurf cost tracking
- [ ] Browser dashboard (`--web`)
- [ ] Budget alerts via system notification

## Contributing

PRs welcome! See [CONTRIBUTING.md](CONTRIBUTING.md).

The codebase is ~1,200 lines across 8 files. We particularly need help with:
- Cost tracking for other AI tools (Cursor, Copilot, Windsurf)
- i18n (Chinese, Japanese, Korean)
- Package distribution (Homebrew, Nix, AUR, Scoop)

## License

MIT
