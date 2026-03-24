"""multiclaude — See how much your AI coding really costs.

One command. One output. No config.
Reads Claude Code session data from ~/.claude/ and prints a cost report.
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from multiclaude.costs import (
    CostSummary,
    ProjectCost,
    detect_ai_tools,
    load_all_costs,
    summarize_costs,
)
from multiclaude.i18n import t
from multiclaude.insights import generate_insights

SPARK = "▁▂▃▄▅▆▇█"
BAR_ON = "█"
BAR_OFF = "░"

# Heat blocks from cold (no spend) to hot (max spend)
HEAT_BLOCKS = " ░▒▓█"

# Cost intensity → color
COST_COLORS = [
    (0, "dim"),           # zero
    (10, "green"),        # low
    (50, "yellow"),       # medium
    (150, "bright_red"),  # high
    (500, "bold red"),    # extreme
]


def _cost_color(value: float) -> str:
    """Return Rich color tag based on cost intensity."""
    color = "dim"
    for threshold, c in COST_COLORS:
        if value >= threshold:
            color = c
    return color


def _spark(values: list[float], width: int = 14) -> str:
    """Render a sparkline from values."""
    vals = values[-width:]
    if not vals or max(vals) == 0:
        return BAR_OFF * len(vals)
    mx = max(vals)
    return "".join(
        SPARK[min(int(v / mx * 7), 7)] if v > 0 else SPARK[0]
        for v in vals
    )


def _colored_spark(values: list[float], width: int = 14) -> str:
    """Render a sparkline with cost-intensity colors."""
    vals = values[-width:]
    if not vals or max(vals) == 0:
        return f"[dim]{BAR_OFF * len(vals)}[/]"
    mx = max(vals)
    parts = []
    for v in vals:
        idx = min(int(v / mx * 7), 7) if v > 0 else 0
        color = _cost_color(v)
        parts.append(f"[{color}]{SPARK[idx]}[/]")
    return "".join(parts)


def _bar(value: float, total: float, width: int = 16) -> str:
    if total <= 0:
        return BAR_OFF * width
    n = min(int(value / total * width), width)
    return BAR_ON * n + BAR_OFF * (width - n)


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


def _heatmap(daily_costs: dict[str, float], weeks: int = 4) -> str:
    """Render a compact contribution-style heatmap for spending.

    Shows a 7-row grid (Mon→Sun) where each cell is a colored block
    representing that day's spend intensity. Like GitHub's graph.
    """
    today = datetime.now()
    total_days = weeks * 7

    # Collect daily costs
    days: list[tuple[str, float]] = []
    for i in range(total_days - 1, -1, -1):
        d = today - timedelta(days=i)
        key = d.strftime("%Y-%m-%d")
        days.append((key, daily_costs.get(key, 0.0)))

    costs = [c for _, c in days]
    mx = max(costs) if costs else 1.0
    if mx == 0:
        mx = 1.0

    # Pad to start on Monday
    first_date = today - timedelta(days=total_days - 1)
    start_weekday = first_date.weekday()
    padded: list[tuple[str, float] | None] = [None] * start_weekday + list(days)
    while len(padded) % 7 != 0:
        padded.append(None)

    num_cols = len(padded) // 7
    day_labels = ["Mo", "  ", "We", "  ", "Fr", "  ", "Su"]

    lines = []
    for row in range(7):
        parts = [f"[dim]{day_labels[row]}[/] "]
        for col in range(num_cols):
            idx = col * 7 + row
            cell = padded[idx] if idx < len(padded) else None
            if cell is None:
                parts.append("[dim]·[/]")
            else:
                _, cost = cell
                if cost == 0:
                    parts.append("[dim]·[/]")
                else:
                    level = min(int(cost / mx * 4), 4)
                    block = "░▒▓█"[min(level, 3)]
                    color = _cost_color(cost)
                    parts.append(f"[{color}]{block}[/]")
        lines.append("".join(parts))

    # Add cost labels below
    legend = (
        f"[dim]·[/]={t('none')} "
        f"[green]░[/]={t('low')} "
        f"[yellow]▒[/]={t('med')} "
        f"[bright_red]▓[/]={t('high')} "
        f"[bold red]█[/]={t('peak')}"
    )

    return "\n".join(lines) + f"\n{legend}"


def print_report(
    summary: CostSummary,
    console: Console,
    budget: float | None = None,
    since: str | None = None,
) -> None:
    """Print the beautiful cost report."""
    console.print()

    # ── Filter context ──
    if since:
        console.print(f"  [dim]{t('showing_since')} {since}[/]")
        console.print()

    # ── Hero number ──
    daily_vals = [c for _, c in summary.daily_costs]
    spark = _colored_spark(daily_vals)

    hero = Table.grid(padding=(0, 2))
    hero.add_column(justify="center")
    hero.add_row(f"[bold]{_cost(summary.total_cost)}[/]")
    hero.add_row(f"[dim]{t('total_spend')}[/]")
    hero.add_row(f"{spark}  [dim]14 days[/]")

    console.print(
        Panel(
            hero,
            title="[bold blue]⬡ MultiClaude[/]",
            border_style="blue",
            padding=(1, 4),
        )
    )

    # ── Summary row with cost-colored values ──
    summary_grid = Table.grid(padding=(0, 2), expand=True)
    summary_grid.add_column(justify="center", ratio=1)
    summary_grid.add_column(justify="center", ratio=1)
    summary_grid.add_column(justify="center", ratio=1)
    summary_grid.add_column(justify="center", ratio=1)

    today_color = _cost_color(summary.cost_today)
    proj_color = _cost_color(summary.projected_monthly / 30) if summary.projected_monthly else "dim"

    summary_grid.add_row(
        f"[bold {today_color}]{_cost(summary.cost_today)}[/]\n[dim]{t('today')}[/]",
        f"[bold]{_cost(summary.cost_this_week)}[/]\n[dim]{t('this_week')}[/]",
        f"[bold]{_cost(summary.cost_this_month)}[/]\n[dim]{t('this_month')}[/]",
        f"[bold {proj_color}]{_cost(summary.projected_monthly)}[/]\n[dim]{t('projected')}[/]",
    )

    console.print(Panel(summary_grid, border_style="dim", padding=(0, 2)))

    # ── Heatmap ──
    if summary.all_daily_costs:
        daily_dict = dict(summary.all_daily_costs)
        heatmap = _heatmap(daily_dict, weeks=4)
        console.print(
            Panel(
                heatmap,
                title=f"[dim]{t('daily_spend')}[/]",
                border_style="dim",
                padding=(0, 1),
            )
        )

    # ── Project breakdown ──
    if not summary.projects:
        console.print("[dim]No project data found in ~/.claude/[/]")
        return

    proj_table = Table(
        show_header=True,
        header_style="dim bold",
        border_style="dim",
        show_edge=False,
        pad_edge=False,
        padding=(0, 1),
        expand=True,
    )
    proj_table.add_column(t("project"), min_width=16, no_wrap=True)
    proj_table.add_column(t("cost"), justify="right", min_width=8)
    proj_table.add_column("", min_width=16)  # bar
    proj_table.add_column(t("today"), justify="right", min_width=7)
    proj_table.add_column(t("trend"), min_width=9)  # per-project sparkline

    max_show = 10
    max_project_cost = summary.projects[0].total_cost if summary.projects else 1.0

    for p in summary.projects[:max_show]:
        # Color-coded cost bar
        bar_color = _cost_color(p.total_cost / max(len(summary.daily_costs), 1))
        bar = _bar(p.total_cost, max_project_cost)

        # Color-coded today spend
        if p.cost_today > 0:
            tc = _cost_color(p.cost_today)
            today = f"[{tc}]{_cost(p.cost_today)}[/]"
        else:
            today = "[dim]—[/]"

        # Per-project colored sparkline
        proj_spark = ""
        if p.daily_costs:
            proj_vals = [c for _, c in p.daily_costs]
            proj_spark = _colored_spark(proj_vals, 7)

        proj_table.add_row(
            f"[bold]{p.name}[/]",
            _cost(p.total_cost),
            f"[{bar_color}]{bar}[/]",
            today,
            proj_spark,
        )

    console.print(proj_table)

    remaining = len(summary.projects) - max_show
    if remaining > 0:
        console.print(f"  [dim]  ...{t('and_more')} {remaining} {t('more')}[/]")

    # ── Budget ──
    if budget and budget > 0:
        console.print()
        used = summary.cost_this_month
        pct = used / budget * 100
        bar_width = 30
        filled = min(int(pct / 100 * bar_width), bar_width)
        bar_str = BAR_ON * filled + BAR_OFF * (bar_width - filled)

        if pct < 60:
            status = "[green]On track[/]"
            bar_color = "green"
        elif pct < 90:
            status = "[yellow]Watch it[/]"
            bar_color = "yellow"
        elif pct < 100:
            status = "[bright_red]Almost there[/]"
            bar_color = "bright_red"
        else:
            status = "[bold red]Over budget![/]"
            bar_color = "bold red"

        budget_text = (
            f"  Budget: [bold]{_cost(budget)}[/]/mo  │  "
            f"Used: [{bar_color}]{pct:.0f}%[/]  │  {status}\n"
            f"  [{bar_color}]{bar_str}[/]  "
            f"[dim]{_cost(used)} of {_cost(budget)}[/]"
        )
        console.print(Panel(budget_text, border_style="dim", padding=(0, 1)))

    # ── Insights ──
    insights = generate_insights(summary)
    if insights:
        console.print()
        for insight in insights:
            console.print(f"  [dim]💡[/] [italic]{insight}[/]")

    # ── Footer ──
    tools = detect_ai_tools()
    tool_names = ", ".join(tools) if tools else "none detected"
    console.print()
    console.print(f"  [dim]Tools: {tool_names}[/]")
    console.print(
        "[dim]  multiclaude --live    real-time dashboard\n"
        "  multiclaude --share   shareable image\n"
        "  multiclaude --budget  monthly budget tracking[/]"
    )
    console.print()


def _print_empty_state(console: Console) -> None:
    """Welcoming first-run message when no data exists yet."""
    console.print()
    welcome = Table.grid(padding=(0, 1))
    welcome.add_column(justify="center")
    welcome.add_row("[bold blue]⬡ MultiClaude[/]")
    welcome.add_row("")
    welcome.add_row(f"[bold]{t('welcome')}[/] {t('no_data_yet')}")
    welcome.add_row("")
    welcome.add_row(f"[dim]{t('run_again')}[/]")
    welcome.add_row(f"[dim]{t('where_money_went')}[/]")
    welcome.add_row("")
    welcome.add_row(f"[dim]{t('data_from')}[/]")

    console.print(Panel(welcome, border_style="blue", padding=(1, 4)))
    console.print()


def _export_share(summary: CostSummary) -> None:
    """Export a shareable SVG (and PNG if cairosvg available) of the cost report."""
    from pathlib import Path
    from rich.terminal_theme import MONOKAI

    export_console = Console(record=True, width=72, force_terminal=True)
    print_report(summary, export_console)

    svg = export_console.export_svg(
        title="⬡ MultiClaude — AI Coding Costs",
        theme=MONOKAI,
    )

    svg_path = Path("multiclaude-costs.svg")
    svg_path.write_text(svg)

    display_console = Console()
    display_console.print(f"\n  [green]✓[/] Saved [bold]{svg_path}[/]")

    # Try PNG export with cairosvg (optional dependency)
    try:
        import cairosvg
        png_path = Path("multiclaude-costs.png")
        cairosvg.svg2png(
            bytestring=svg.encode("utf-8"),
            write_to=str(png_path),
            scale=2,
        )
        display_console.print(f"  [green]✓[/] Saved [bold]{png_path}[/] (2x retina)")
    except ImportError:
        display_console.print(
            "  [dim]Tip: pip install cairosvg for PNG export too[/]"
        )

    display_console.print(
        "  [dim]Share it on Twitter, your blog, or your README![/]\n"
    )


def _detect_repo_url() -> str:
    """Try to detect the GitHub repo URL from git remote."""
    import subprocess
    try:
        result = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            capture_output=True, text=True, timeout=3,
        )
        url = result.stdout.strip()
        # Convert SSH to HTTPS
        if url.startswith("git@github.com:"):
            url = url.replace("git@github.com:", "https://github.com/")
        if url.endswith(".git"):
            url = url[:-4]
        if url.startswith("https://"):
            return url
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError):
        pass
    return ""


def _print_badge(summary: CostSummary) -> None:
    """Print a Markdown badge for README — shows total AI cost of the project."""
    from urllib.parse import quote

    cost = summary.total_cost
    if cost < 1:
        cost_str = f"${cost:.2f}"
    elif cost < 1000:
        cost_str = f"${cost:.0f}"
    else:
        cost_str = f"${cost:,.0f}"

    label = quote("AI Cost")
    value = quote(cost_str)
    color = "blue"

    badge_url = f"https://img.shields.io/badge/{label}-{value}-{color}"

    repo_url = _detect_repo_url()
    if repo_url:
        markdown = f"[![AI Cost]({badge_url})]({repo_url})"
    else:
        markdown = f"![AI Cost]({badge_url})"

    console = Console()
    console.print()
    console.print("  [bold]Add this to your README:[/]")
    console.print()
    console.print(f"  {markdown}")
    console.print()
    console.print(f"  [dim]Preview: {badge_url}[/]")
    console.print()
    console.print(
        '  [dim]Shows the world what it cost to build your project with AI.[/]'
    )
    console.print()


def _filter_since(
    messages: list, since: str
) -> list:
    """Filter messages to a time range.

    'yesterday' returns only yesterday's messages (not today).
    All other ranges return from cutoff to now.
    """
    from datetime import timezone as tz

    tzinfo = messages[0].timestamp.tzinfo if messages else tz.utc
    now = datetime.now(tz=tzinfo)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    since_lower = since.lower().strip()
    upper_bound = now  # default: no upper limit

    # Named ranges
    if since_lower == "today":
        cutoff = today_start
    elif since_lower == "yesterday":
        cutoff = today_start - timedelta(days=1)
        upper_bound = today_start  # exclude today
    elif since_lower == "week":
        cutoff = today_start - timedelta(days=7)
    elif since_lower == "month":
        cutoff = today_start - timedelta(days=30)
    # Numeric shorthand: 7d, 14d, 30d
    elif since_lower.endswith("d") and since_lower[:-1].isdigit():
        days = int(since_lower[:-1])
        cutoff = today_start - timedelta(days=days)
    # ISO date: 2026-03-01
    elif len(since_lower) == 10 and since_lower[4] == "-":
        try:
            dt = datetime.strptime(since_lower, "%Y-%m-%d")
            dt = dt.replace(tzinfo=tzinfo)
            cutoff = dt
        except ValueError:
            cutoff = today_start - timedelta(days=7)
    else:
        cutoff = today_start - timedelta(days=7)

    return [m for m in messages if cutoff <= m.timestamp < upper_bound]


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
        "--live", "-l",
        action="store_true",
        help="Launch real-time cost dashboard",
    )
    parser.add_argument(
        "--watch", "-w",
        action="store_true",
        help="Alias for --live",
    )
    parser.add_argument(
        "--share",
        action="store_true",
        help="Export a shareable SVG image of your cost report",
    )
    parser.add_argument(
        "--badge",
        action="store_true",
        help="Output a Markdown badge for your README",
    )
    parser.add_argument(
        "--budget",
        type=float,
        metavar="USD",
        help="Set monthly budget and show progress (e.g. --budget 500)",
    )
    parser.add_argument(
        "--since",
        type=str,
        metavar="WHEN",
        help="Filter to a time range: today, yesterday, 7d, 30d, or YYYY-MM-DD",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output as JSON",
    )

    args = parser.parse_args()

    if args.live or args.watch:
        run_watch()
        return

    # Load data
    messages = load_all_costs()
    if not messages:
        console = Console()
        _print_empty_state(console)
        sys.exit(0)

    # Apply time filter
    if args.since:
        messages = _filter_since(messages, args.since)
        if not messages:
            console = Console()
            console.print(f"\n  [yellow]No data found since {args.since}[/]\n")
            sys.exit(0)

    summary = summarize_costs(messages)

    if args.share:
        _export_share(summary)
        return

    if args.badge:
        _print_badge(summary)
        return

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
            "model_breakdown": [
                {
                    "model": mc.model,
                    "short_name": mc.short_name,
                    "cost": mc.cost,
                    "messages": mc.messages,
                }
                for mc in summary.model_breakdown
            ],
            "projects": [
                {
                    "name": p.name,
                    "cost": p.total_cost,
                    "messages": p.total_messages,
                    "cost_today": p.cost_today,
                    "models": sorted(p.models_used),
                }
                for p in summary.projects
            ],
        }
        print(json.dumps(data, indent=2))
        return

    console = Console()
    print_report(summary, console, budget=args.budget, since=args.since)


if __name__ == "__main__":
    main()
