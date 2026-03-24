"""Cost dashboard — the primary TUI view showing AI coding spend.

Designed to be understood in 3 seconds. Glance and go.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widget import Widget
from textual.widgets import Label, Static

from multiclaude.costs import CostSummary, ProjectCost
from multiclaude.insights import generate_insights


SPARK = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float], width: int = 14) -> str:
    if not values or max(values) == 0:
        return "░" * width
    mx = max(values)
    return "".join(
        SPARK[int(v / mx * (len(SPARK) - 1))] if mx > 0 else SPARK[0]
        for v in values[-width:]
    )


def _bar(value: float, total: float, width: int = 16) -> str:
    if total == 0:
        return "░" * width
    filled = min(int(value / total * width), width)
    return "█" * filled + "░" * (width - filled)


def _cost(value: float) -> str:
    if value == 0:
        return "—"
    if value < 0.01:
        return f"${value:.4f}"
    if value < 10:
        return f"${value:.2f}"
    if value < 1000:
        return f"${value:.1f}"
    return f"${value:,.0f}"


class CostDashboard(Widget):
    """Main cost dashboard — consumer-friendly, screenshot-worthy."""

    DEFAULT_CSS = """
    CostDashboard {
        height: 1fr;
        padding: 1 2;
    }

    /* Hero number */
    CostDashboard .hero-section {
        height: 5;
        content-align: center middle;
        text-align: center;
        margin-bottom: 1;
    }
    CostDashboard .hero-amount {
        text-style: bold;
        height: 1;
        text-align: center;
    }
    CostDashboard .hero-label {
        color: $text-muted;
        height: 1;
        text-align: center;
    }
    CostDashboard .hero-spark {
        color: $success;
        height: 1;
        text-align: center;
    }

    /* Summary cards */
    CostDashboard .summary-row {
        height: 4;
        margin-bottom: 1;
    }
    CostDashboard .summary-card {
        width: 1fr;
        height: 4;
        border: round $accent-darken-3;
        padding: 0 2;
        margin: 0 1 0 0;
        content-align: center middle;
        text-align: center;
    }
    CostDashboard .summary-card .card-value {
        text-style: bold;
        height: 1;
        text-align: center;
    }
    CostDashboard .summary-card .card-label {
        color: $text-muted;
        height: 1;
        text-align: center;
    }

    /* Project list */
    CostDashboard .project-header {
        color: $text-muted;
        height: 1;
        padding: 0 1;
        margin-top: 1;
    }
    CostDashboard .project-row {
        height: 1;
        padding: 0 1;
    }
    CostDashboard .project-row:hover {
        background: $surface;
    }

    /* Insights */
    CostDashboard .insights-section {
        height: auto;
        margin-top: 1;
        padding: 0 1;
    }
    CostDashboard .insight-line {
        color: $text-muted;
        height: 1;
    }
    """

    def __init__(self, summary: CostSummary, budget: float = 0, **kwargs) -> None:
        super().__init__(**kwargs)
        self._summary = summary
        self._budget = budget

    def compose(self) -> ComposeResult:
        s = self._summary

        # ── Hero ──
        daily_values = [c for _, c in s.daily_costs]
        spark = _sparkline(daily_values)

        with Vertical(classes="hero-section"):
            yield Label(f"[bold]{_cost(s.total_cost)}[/]", classes="hero-amount")
            yield Label("total spend", classes="hero-label")
            yield Label(f"[green]{spark}[/]  [dim]14 days[/]", classes="hero-spark")

        # ── Summary cards ──
        with Horizontal(classes="summary-row"):
            with Vertical(classes="summary-card"):
                yield Label(f"[bold]{_cost(s.cost_today)}[/]", classes="card-value")
                yield Label("today", classes="card-label")

            with Vertical(classes="summary-card"):
                yield Label(f"[bold]{_cost(s.cost_this_week)}[/]", classes="card-value")
                yield Label("this week", classes="card-label")

            with Vertical(classes="summary-card"):
                yield Label(f"[bold]{_cost(s.cost_this_month)}[/]", classes="card-value")
                yield Label("this month", classes="card-label")

            with Vertical(classes="summary-card"):
                yield Label(f"[bold]{_cost(s.projected_monthly)}[/]", classes="card-value")
                yield Label("projected", classes="card-label")

        # ── Projects ──
        yield Label(
            f"{'Project':<20s} {'Cost':>8s}  {'':<16s}  {'Today':>7s}  {'Trend':<9s}",
            classes="project-header",
        )

        max_cost = s.projects[0].total_cost if s.projects else 1.0
        for p in s.projects[:12]:
            bar = _bar(p.total_cost, max_cost)
            today = _cost(p.cost_today) if p.cost_today > 0 else "[dim]—[/]"
            proj_spark = ""
            if p.daily_costs:
                proj_vals = [c for _, c in p.daily_costs]
                proj_spark = f"[green]{_sparkline(proj_vals, 7)}[/]"

            yield Label(
                f"{p.name:<20s} {_cost(p.total_cost):>8s}  "
                f"[green]{bar}[/]  {today:>7s}  {proj_spark}",
                classes="project-row",
            )

        if len(s.projects) > 12:
            remaining = len(s.projects) - 12
            yield Label(
                f"[dim]  ...and {remaining} more[/]",
                classes="project-row",
            )

        # ── Insights ──
        insights = generate_insights(s)
        if insights:
            with Vertical(classes="insights-section"):
                for insight in insights:
                    yield Label(
                        f"[dim]💡[/] [italic]{insight}[/]",
                        classes="insight-line",
                    )

    def refresh_data(self, summary: CostSummary) -> None:
        self._summary = summary
        self.refresh(layout=True)
