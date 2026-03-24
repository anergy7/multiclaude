# ⬡ MultiClaude

**See how much your AI coding really costs.**

One command. Zero config. Reads your local Claude Code data and shows where every dollar went.

```
$ multiclaude

                      ⬡ MultiClaude — Your AI Coding Costs

╭──────────────────────────────────────────────────────────────────────╮
│                                                                      │
│       Today   $108.7   ▂▂▁▁▁▁▁▁▃▁▂▃█▁                               │
│   This Week   $1,274   avg $241/day                                  │
│  This Month   $3,716   → $7,240 projected                           │
│    All Time   $3,725   13,079 messages                               │
│                                                                      │
╰──────────────────────────────────────────────────────────────────────╯

Project            ┃     Cost ┃    % ┃                      ┃    Today ┃  Msgs
━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━
my-saas-app        │   $786.4 │  21% │ ████████████████████ │        — │ 1,754
backend-api        │   $769.3 │  21% │ ███████████████████░ │    $39.4 │ 3,134
mobile-app         │   $465.2 │  13% │ ███████████░░░░░░░░░ │    $10.8 │ 1,354
infra              │   $320.1 │   9% │ ████████░░░░░░░░░░░░ │    $50.1 │ 1,396
ml-pipeline        │   $250.7 │   7% │ ██████░░░░░░░░░░░░░░ │        — │   704
...and 20 more
```

## Why

Every developer using Claude Code is spending money — but nobody has a dashboard for it. It's like driving without a fuel gauge.

MultiClaude reads your local Claude Code session data (`~/.claude/`) and gives you instant visibility into:

- **How much you're spending** — today, this week, this month
- **Where the money goes** — per-project breakdown with proportional bars
- **Spending trends** — 14-day sparkline shows your daily pattern
- **Monthly projection** — see where you're headed before the bill arrives

No API keys. No cloud. No config. Just run `multiclaude`.

## Install

```bash
pip install multiclaude
```

Or with [pipx](https://pipx.pypa.io/) (recommended):

```bash
pipx install multiclaude
```

## Usage

```bash
# Cost report (default)
multiclaude

# Machine-readable JSON output
multiclaude --json

# Live TUI dashboard
multiclaude --watch
```

## How It Works

Claude Code stores conversation data in `~/.claude/projects/`. MultiClaude parses these JSONL files, extracts token usage from each API message, and calculates costs using official model pricing:

| Model | Input | Output | Cache Read | Cache Write |
|-------|-------|--------|------------|-------------|
| Opus 4 | $15/M | $75/M | $1.50/M | $18.75/M |
| Sonnet 4 | $3/M | $15/M | $0.30/M | $3.75/M |
| Haiku 4 | $0.80/M | $4/M | $0.08/M | $1/M |

All data stays local. Nothing is sent anywhere.

## Roadmap

- [ ] `--budget 200` — Budget alerts
- [ ] `--since yesterday` — Time range filtering
- [ ] `--trend` — Week-over-week comparison
- [ ] `--web` — Browser dashboard
- [ ] Cursor / Copilot cost tracking

## Contributing

PRs welcome! The codebase is intentionally small:

- `src/multiclaude/costs.py` — Data engine (reads sessions, calculates costs)
- `src/multiclaude/cli.py` — Pretty printer (rich tables + sparklines)

That's the whole product. ~400 lines.

## License

MIT
