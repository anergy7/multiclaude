"""Cost dashboard — the primary view showing AI coding spend at a glance.

Designed to be understood in 3 seconds. No interaction needed.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widget import Widget
from textual.widgets import Label, Static

from multiclaude.costs import CostSummary, ProjectCost


SPARKLINE_CHARS = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float], width: int = 14) -> str:
    """Render a sparkline from values using Unicode block chars."""
    if not values or max(values) == 0:
        return "░" * width

    mx = max(values)
    result = []
    for v in values[-width:]:
        idx = int(v / mx * (len(SPARKLINE_CHARS) - 1)) if mx > 0 else 0
        result.append(SPARKLINE_CHARS[idx])
    return "".join(result)


def _bar(value: float, total: float, width: int = 20) -> str:
    """Render a progress bar."""
    if total == 0:
        return "░" * width
    filled = int(value / total * width)
    filled = min(filled, width)
    return "█" * filled + "░" * (width - filled)


def _cost_str(value: float) -> str:
    """Format a cost value."""
    if value < 0.01:
        return f"${value:.4f}"
    if value < 10:
        return f"${value:.2f}"
    if value < 1000:
        return f"${value:.1f}"
    return f"${value:,.0f}"


class CostDashboard(Widget):
    """Main cost dashboard showing spending overview."""

    DEFAULT_CSS = """
    CostDashboard {
        height: 1fr;
        padding: 1 2;
    }

    /* Summary row */
    CostDashboard .summary-row {
        height: 5;
        margin-bottom: 1;
    }
    CostDashboard .summary-card {
        width: 1fr;
        height: 5;
        border: round $accent-darken-3;
        padding: 0 2;
        margin: 0 1 0 0;
        background: $surface;
    }
    CostDashboard .summary-card .card-label {
        color: $text-muted;
        height: 1;
    }
    CostDashboard .summary-card .card-value {
        text-style: bold;
        height: 1;
    }
    CostDashboard .summary-card .card-sub {
        color: $text-muted;
        height: 1;
    }

    /* Sparkline section */
    CostDashboard .sparkline-section {
        height: 3;
        margin-bottom: 1;
        padding: 0 1;
    }
    CostDashboard .sparkline-label {
        color: $text-muted;
        height: 1;
    }
    CostDashboard .sparkline-chart {
        height: 1;
        color: $success;
        text-style: bold;
    }

    /* Project table */
    CostDashboard .project-header {
        color: $text-muted;
        text-style: bold;
        height: 1;
        margin-top: 1;
        padding: 0 1;
        border-bottom: solid $accent-darken-3;
    }
    CostDashboard .project-row {
        height: 1;
        padding: 0 1;
    }
    CostDashboard .project-row:hover {
        background: $surface;
    }

    /* Budget bar */
    CostDashboard .budget-section {
        dock: bottom;
        height: 3;
        padding: 0 1;
        border-top: solid $accent-darken-3;
        margin-top: 1;
    }
    """

    def __init__(self, summary: CostSummary, budget: float = 0, **kwargs) -> None:
        super().__init__(**kwargs)
        self._summary = summary
        self._budget = budget

    def compose(self) -> ComposeResult:
        s = self._summary

        # ── Summary cards row ──
        with Horizontal(classes="summary-row"):
            with Vertical(classes="summary-card"):
                yield Label("Today", classes="card-label")
                yield Label(f"[bold]{_cost_str(s.cost_today)}[/]", classes="card-value")
                yield Label(f"{_count_today_msgs(s)} messages", classes="card-sub")

            with Vertical(classes="summary-card"):
                yield Label("This Week", classes="card-label")
                yield Label(f"[bold]{_cost_str(s.cost_this_week)}[/]", classes="card-value")
                yield Label(f"avg {_cost_str(s.daily_average)}/day", classes="card-sub")

            with Vertical(classes="summary-card"):
                yield Label("This Month", classes="card-label")
                yield Label(f"[bold]{_cost_str(s.cost_this_month)}[/]", classes="card-value")
                yield Label(f"~{_cost_str(s.projected_monthly)} projected", classes="card-sub")

            with Vertical(classes="summary-card"):
                yield Label("All Time", classes="card-label")
                yield Label(f"[bold]{_cost_str(s.total_cost)}[/]", classes="card-value")
                yield Label(f"{s.total_messages:,} messages", classes="card-sub")

        # ── Sparkline ──
        daily_values = [c for _, c in s.daily_costs]
        spark = _sparkline(daily_values)
        with Vertical(classes="sparkline-section"):
            yield Label("── Daily Spend (14 days) ──", classes="sparkline-label")
            yield Label(f"[green]{spark}[/]", classes="sparkline-chart")

        # ── Project breakdown ──
        yield Label(
            f"{'Project':<22s} {'Cost':>9s}  {'%':>5s}  {'Bar':<20s}  {'Today':>8s}",
            classes="project-header",
        )

        for p in s.projects[:15]:
            pct = (p.total_cost / s.total_cost * 100) if s.total_cost > 0 else 0
            bar = _bar(p.total_cost, s.total_cost)
            today = _cost_str(p.cost_today) if p.cost_today > 0 else "[dim]—[/]"
            models_short = _short_model(p.models_used)

            yield Label(
                f"{p.name:<22s} {_cost_str(p.total_cost):>9s}  {pct:>4.0f}%  "
                f"[green]{bar}[/]  {today:>8s}",
                classes="project-row",
            )

        if len(s.projects) > 15:
            remaining = len(s.projects) - 15
            yield Label(
                f"[dim]  ... and {remaining} more projects[/]",
                classes="project-row",
            )

        # ── Budget section ──
        if self._budget > 0:
            used_pct = s.cost_this_month / self._budget * 100
            bar = _bar(s.cost_this_month, self._budget, 30)
            status = "🟢 On track" if used_pct < 80 else ("🟡 Warning" if used_pct < 100 else "🔴 Over budget")
            with Vertical(classes="budget-section"):
                yield Label(
                    f"Budget: {_cost_str(self._budget)}/mo  │  "
                    f"Used: {used_pct:.0f}%  │  {status}"
                )
                yield Label(f"[green]{bar}[/]")

    def refresh_data(self, summary: CostSummary) -> None:
        """Update with new data — triggers full recompose."""
        self._summary = summary
        self.refresh(layout=True)


def _count_today_msgs(s: CostSummary) -> int:
    """Rough count of today's messages from project data."""
    # This is an approximation since we don't store per-day message counts
    # in the summary. For a better UX we'd need to enhance the summary.
    return sum(1 for p in s.projects if p.cost_today > 0)


def _short_model(models: frozenset[str]) -> str:
    """Abbreviate model names."""
    shorts = []
    for m in sorted(models):
        if "opus" in m:
            shorts.append("opus")
        elif "sonnet" in m:
            shorts.append("sonnet")
        elif "haiku" in m:
            shorts.append("haiku")
    return "/".join(shorts) if shorts else "?"
