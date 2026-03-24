"""multiclaude — See how much your AI coding really costs.

One command. One output. No config.
Reads Claude Code session data from ~/.claude/ and prints a cost report.
"""

from __future__ import annotations

import argparse
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from multiclaude.costs import load_all_costs, summarize_costs, CostSummary, ProjectCost

SPARKLINE = "▁▂▃▄▅▆▇█"
BLOCK_FULL = "█"
BLOCK_EMPTY = "░"


def _spark(values: list[float]) -> str:
    if not values or max(values) == 0:
        return BLOCK_EMPTY * len(values)
    mx = max(values)
    return "".join(
        SPARKLINE[min(int(v / mx * 7), 7)] if v > 0 else SPARKLINE[0]
        for v in values
    )


def _bar(value: float, total: float, width: int = 20) -> str:
    if total <= 0:
        return BLOCK_EMPTY * width
    n = min(int(value / total * width), width)
    return BLOCK_FULL * n + BLOCK_EMPTY * (width - n)


def _cost(v: float) -> str:
    if v == 0:
        return "—"
    if v < 0.01:
        return f"${v:.4f}"
    if v < 10:
        return f"${v:.2f}"
    if v < 1000:
        return f"${v:.1f}"
    return f"${v:,.0f}"


def print_report(summary: CostSummary, console: Console) -> None:
    """Print the full cost report."""

    # ── Header ──
    console.print()
    console.print("[bold blue]⬡ MultiClaude[/] — Your AI Coding Costs", justify="center")
    console.print()

    # ── Summary cards ──
    summary_table = Table.grid(padding=(0, 3))
    summary_table.add_column(justify="right", style="dim")
    summary_table.add_column(justify="right", style="bold")
    summary_table.add_column(style="dim")

    daily_vals = [c for _, c in summary.daily_costs]
    spark = _spark(daily_vals)

    summary_table.add_row("Today", _cost(summary.cost_today), f"[green]{spark}[/]")
    summary_table.add_row(
        "This Week",
        _cost(summary.cost_this_week),
        f"avg {_cost(summary.daily_average)}/day",
    )
    summary_table.add_row(
        "This Month",
        _cost(summary.cost_this_month),
        f"→ {_cost(summary.projected_monthly)} projected",
    )
    summary_table.add_row(
        "All Time",
        _cost(summary.total_cost),
        f"{summary.total_messages:,} messages",
    )

    console.print(
        Panel(summary_table, border_style="blue", padding=(1, 2)),
    )

    # ── Project breakdown ──
    if not summary.projects:
        console.print("[dim]No project data found in ~/.claude/[/]")
        return

    console.print()

    proj_table = Table(
        show_header=True,
        header_style="dim",
        border_style="dim",
        show_edge=False,
        pad_edge=False,
        padding=(0, 1),
    )
    proj_table.add_column("Project", style="bold", min_width=18)
    proj_table.add_column("Cost", justify="right", min_width=8)
    proj_table.add_column("%", justify="right", min_width=4)
    proj_table.add_column("", min_width=20)  # bar
    proj_table.add_column("Today", justify="right", style="dim", min_width=8)
    proj_table.add_column("Msgs", justify="right", style="dim", min_width=6)

    max_show = 15
    # Scale bars relative to highest project (not total) for better visual
    max_project_cost = summary.projects[0].total_cost if summary.projects else 1.0
    for i, p in enumerate(summary.projects[:max_show]):
        pct = p.total_cost / summary.total_cost * 100 if summary.total_cost > 0 else 0
        bar = _bar(p.total_cost, max_project_cost)
        today = _cost(p.cost_today) if p.cost_today > 0 else "[dim]—[/]"

        proj_table.add_row(
            p.name,
            _cost(p.total_cost),
            f"{pct:.0f}%",
            f"[green]{bar}[/]",
            today,
            f"{p.total_messages:,}",
        )

    console.print(proj_table)

    remaining = len(summary.projects) - max_show
    if remaining > 0:
        console.print(f"  [dim]...and {remaining} more projects[/]")

    console.print()

    # ── Hint ──
    console.print(
        "[dim]  multiclaude --watch   live dashboard\n"
        "  multiclaude --web     browser dashboard (coming soon)[/]"
    )
    console.print()


def run_watch() -> None:
    """Launch the TUI dashboard."""
    from multiclaude.app import main as tui_main
    tui_main()


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="multiclaude",
        description="See how much your AI coding really costs.",
    )
    parser.add_argument(
        "--watch", "-w",
        action="store_true",
        help="Launch live TUI dashboard",
    )
    parser.add_argument(
        "--web",
        action="store_true",
        help="Open browser dashboard (coming soon)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    if args.watch:
        run_watch()
        return

    if args.web:
        print("⬡ Web dashboard coming soon. Use --watch for TUI dashboard.")
        sys.exit(0)

    # Load data
    messages = load_all_costs()
    if not messages:
        console = Console()
        console.print("[yellow]⬡ No Claude Code session data found.[/]")
        console.print("[dim]  Make sure you've used Claude Code (the CLI) at least once.[/]")
        console.print("[dim]  Data is read from ~/.claude/projects/[/]")
        sys.exit(1)

    summary = summarize_costs(messages)

    if args.json:
        import json
        data = {
            "total_cost": summary.total_cost,
            "total_messages": summary.total_messages,
            "cost_today": summary.cost_today,
            "cost_this_week": summary.cost_this_week,
            "cost_this_month": summary.cost_this_month,
            "projected_monthly": summary.projected_monthly,
            "daily_average": summary.daily_average,
            "projects": [
                {
                    "name": p.name,
                    "cost": p.total_cost,
                    "messages": p.total_messages,
                    "cost_today": p.cost_today,
                    "models": list(p.models_used),
                }
                for p in summary.projects
            ],
        }
        print(json.dumps(data, indent=2))
        return

    console = Console()
    print_report(summary, console)


if __name__ == "__main__":
    main()
