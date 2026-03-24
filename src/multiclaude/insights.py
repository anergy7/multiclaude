"""Generate human-friendly insights from cost data.

Turns raw numbers into "oh wow" moments that get shared on Twitter.
"""

from __future__ import annotations

from multiclaude.costs import CostSummary


def generate_insights(summary: CostSummary) -> list[str]:
    """Generate 1-3 interesting insights from the cost data."""
    insights: list[str] = []

    # Model cost dominance
    if summary.model_breakdown:
        top = summary.model_breakdown[0]
        if summary.total_cost > 0:
            pct = top.cost / summary.total_cost * 100
            if pct > 60:
                insights.append(
                    f"{top.short_name} accounts for {pct:.0f}% of your total spend"
                )

    # Weekday vs weekend pattern
    if summary.weekday_days > 0 and summary.weekend_days > 0:
        weekday_avg = summary.weekday_cost / max(summary.weekday_days, 1)
        weekend_avg = summary.weekend_cost / max(summary.weekend_days, 1)
        if weekday_avg > 0 and weekend_avg > 0:
            ratio = weekday_avg / weekend_avg
            if ratio > 2:
                insights.append(
                    f"You spend {ratio:.0f}x more on weekdays than weekends"
                )
            elif ratio < 0.5:
                inv = weekend_avg / weekday_avg
                insights.append(
                    f"Weekend coding costs {inv:.0f}x more than weekdays"
                )

    # Most expensive project today
    if summary.cost_today > 0:
        today_projects = sorted(
            summary.projects, key=lambda p: p.cost_today, reverse=True
        )
        if today_projects and today_projects[0].cost_today > 0:
            top_today = today_projects[0]
            insights.append(
                f"Biggest spender today: {top_today.name} (${top_today.cost_today:.2f})"
            )

    # Projection shock
    if summary.projected_monthly > 500:
        insights.append(
            f"On pace to spend ${summary.projected_monthly:,.0f} this month"
        )

    # Cache efficiency
    total_cache_read = sum(p.total_cache_read for p in summary.projects)
    total_input = sum(p.total_tokens_in for p in summary.projects) + total_cache_read
    if total_input > 0:
        cache_pct = total_cache_read / total_input * 100
        if cache_pct > 50:
            insights.append(
                f"Cache hit rate: {cache_pct:.0f}% — saving you real money"
            )

    # Busiest project this week
    if summary.cost_this_week > 0:
        week_projects = sorted(
            summary.projects, key=lambda p: p.cost_this_week, reverse=True
        )
        if (
            week_projects
            and week_projects[0].cost_this_week > 0
            and not any("Biggest spender today" in i for i in insights)
        ):
            top_week = week_projects[0]
            pct = top_week.cost_this_week / summary.cost_this_week * 100
            if pct > 40:
                insights.append(
                    f"{top_week.name} is {pct:.0f}% of this week's spend"
                )

    # Relatable comparison (always add as the last insight if we have room)
    if len(insights) < 3 and summary.total_cost > 1:
        comparison = _relatable_cost(summary.total_cost)
        if comparison:
            insights.append(comparison)

    return insights[:3]


def _relatable_cost(total: float) -> str:
    """Turn a dollar amount into something relatable."""
    # Ordered from high to low
    comparisons = [
        (10000, lambda c: f"That's a used car — ${c:,.0f} on AI coding"),
        (5000, lambda c: f"${c:,.0f} = {c / 15:.0f} months of Netflix"),
        (2000, lambda c: f"${c:,.0f} = {c / 6:.0f} cups of fancy coffee"),
        (500, lambda c: f"${c:,.0f} = {c / 15:.0f} months of Spotify"),
        (100, lambda c: f"${c:,.0f} = {c / 5:.0f} lattes"),
        (10, lambda c: f"${c:.2f} — still cheaper than a lunch"),
    ]
    for threshold, formatter in comparisons:
        if total >= threshold:
            return formatter(total)
    return ""
