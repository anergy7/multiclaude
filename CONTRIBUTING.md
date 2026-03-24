# Contributing to MultiClaude

Thanks for your interest! MultiClaude is intentionally small and focused.

## Quick Start

```bash
git clone https://github.com/user/multiclaude.git
cd multiclaude
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,tui,share]"
multiclaude  # should show your cost report
```

## Architecture

The entire codebase is ~6 files:

| File | Purpose |
|------|---------|
| `costs.py` | Data engine — reads `~/.claude/` JSONL, calculates costs |
| `cli.py` | Pretty printer — Rich tables, sparklines, heatmap |
| `insights.py` | Smart insights — turns numbers into "oh wow" moments |
| `app.py` | TUI — Textual live dashboard |
| `widgets/cost_dashboard.py` | TUI widget for cost display |
| `widgets/status_footer.py` | TUI keyboard hints |

## What We Need Help With

- **More AI tools**: Cursor, Copilot, Windsurf cost tracking
- **Better insights**: More patterns to detect in spending data
- **Distribution**: Homebrew, Nix, Scoop, AUR packages
- **i18n**: Chinese, Japanese, Korean translations
- **Tests**: We need more coverage

## Guidelines

1. **Keep it small.** We ship ~1200 lines. Think twice before adding.
2. **No config needed.** Zero-config is a feature, not a limitation.
3. **Local only.** Never send data anywhere. Privacy is non-negotiable.
4. **Beautiful output.** Every change should look good in a screenshot.

## Running Tests

```bash
pytest
pytest --cov=multiclaude
```

## Commit Messages

```
feat: add Cursor cost tracking
fix: handle empty JSONL files
```

## Need Help?

Open an issue! We're friendly.
