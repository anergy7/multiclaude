"""Cost analyzer — reads Claude Code session data to calculate spending.

Parses ~/.claude/projects/*//*.jsonl for usage data per message.
All data is local, no API calls needed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from collections import defaultdict


# Pricing per million tokens (USD)
MODEL_PRICING: dict[str, dict[str, float]] = {
    "claude-opus-4-6": {
        "input": 15.0, "output": 75.0,
        "cache_read": 1.5, "cache_write": 18.75,
    },
    "claude-opus-4-5": {
        "input": 15.0, "output": 75.0,
        "cache_read": 1.5, "cache_write": 18.75,
    },
    "claude-sonnet-4-6": {
        "input": 3.0, "output": 15.0,
        "cache_read": 0.3, "cache_write": 3.75,
    },
    "claude-sonnet-4-5": {
        "input": 3.0, "output": 15.0,
        "cache_read": 0.3, "cache_write": 3.75,
    },
    "claude-haiku-4-5": {
        "input": 0.80, "output": 4.0,
        "cache_read": 0.08, "cache_write": 1.0,
    },
}

DEFAULT_PRICING = {"input": 3.0, "output": 15.0, "cache_read": 0.3, "cache_write": 3.75}

CLAUDE_DIR = Path.home() / ".claude"
PROJECTS_DIR = CLAUDE_DIR / "projects"


@dataclass(frozen=True)
class MessageCost:
    """Cost of a single API message."""

    timestamp: datetime
    project: str
    model: str
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens + self.cache_read_tokens + self.cache_write_tokens


@dataclass(frozen=True)
class ModelCost:
    """Cost breakdown for a single model."""

    model: str
    cost: float
    messages: int
    tokens_in: int
    tokens_out: int

    @property
    def short_name(self) -> str:
        if "opus" in self.model:
            return "Opus"
        if "sonnet" in self.model:
            return "Sonnet"
        if "haiku" in self.model:
            return "Haiku"
        return self.model.split("-")[1].title() if "-" in self.model else self.model


@dataclass(frozen=True)
class ProjectCost:
    """Aggregated cost for one project."""

    name: str
    total_cost: float
    total_messages: int
    total_tokens_in: int
    total_tokens_out: int
    total_cache_read: int
    total_cache_write: int
    models_used: frozenset[str]
    cost_today: float = 0.0
    cost_this_week: float = 0.0
    cost_this_month: float = 0.0
    daily_costs: tuple[tuple[str, float], ...] = ()  # per-project sparkline

    @property
    def total_tokens(self) -> int:
        return self.total_tokens_in + self.total_tokens_out + self.total_cache_read + self.total_cache_write


@dataclass(frozen=True)
class CostSummary:
    """Complete cost summary across all projects."""

    projects: tuple[ProjectCost, ...]
    total_cost: float
    total_messages: int
    cost_today: float
    cost_this_week: float
    cost_this_month: float
    daily_costs: tuple[tuple[str, float], ...]  # (date_str, cost) for sparkline
    all_daily_costs: tuple[tuple[str, float], ...] = ()  # all days for heatmap
    model_breakdown: tuple[ModelCost, ...] = ()
    weekday_cost: float = 0.0
    weekend_cost: float = 0.0
    weekday_days: int = 0
    weekend_days: int = 0

    @property
    def daily_average(self) -> float:
        if not self.daily_costs:
            return 0.0
        return sum(c for _, c in self.daily_costs) / len(self.daily_costs)

    @property
    def projected_monthly(self) -> float:
        if self.daily_average == 0:
            return 0.0
        return self.daily_average * 30


def _parse_project_name(dir_name: str) -> str:
    """Extract readable project name from directory name.

    Claude stores projects as '-Users-x-git-melora-web' (path with - as separator).
    We reconstruct the last path component as the project name.
    """
    # The dir name is a path like /Users/x/git/melora-web encoded with - as separator
    # Strategy: find the last meaningful directory name
    # Split by -, filter out common path segments
    if not dir_name or dir_name == "-":
        return "(unknown)"

    # Try to find the original path structure
    # e.g. "-Users-x-git-melora-web" → split → ["", "Users", "x", "git", "melora", "web"]
    # We want the last 1-2 meaningful parts after common path prefixes
    parts = dir_name.split("-")

    # Remove empty strings and common path segments
    skip_exact = {"", "Users", "home"}
    # Find where the "project name" starts — after the user's home path
    # Look for "git", "projects", "code", "src", "repos" as markers
    markers = {"git", "projects", "code", "src", "repos", "dev", "workspace", "work", "Documents"}

    marker_idx = -1
    for i, part in enumerate(parts):
        if part in markers:
            marker_idx = i

    if marker_idx >= 0 and marker_idx < len(parts) - 1:
        # Everything after the last marker is the project name
        name_parts = [p for p in parts[marker_idx + 1:] if p]
        if name_parts:
            return "-".join(name_parts)

    # Fallback: take last non-skip parts
    meaningful = [p for p in parts if p and p not in skip_exact and p not in markers and len(p) > 1]
    if meaningful:
        # If only one part, return it. If multiple, take last 1-2.
        if len(meaningful) == 1:
            return meaningful[0]
        return "-".join(meaningful[-2:])

    return dir_name


def _calc_cost(
    usage: dict, model: str
) -> tuple[int, int, int, int, float]:
    """Calculate cost from usage dict. Returns (in, out, cache_read, cache_write, cost_usd)."""
    pricing = MODEL_PRICING.get(model, DEFAULT_PRICING)

    inp = usage.get("input_tokens", 0)
    out = usage.get("output_tokens", 0)
    cache_read = usage.get("cache_read_input_tokens", 0)
    cache_write = usage.get("cache_creation_input_tokens", 0)

    cost = (
        inp * pricing["input"] / 1_000_000
        + out * pricing["output"] / 1_000_000
        + cache_read * pricing["cache_read"] / 1_000_000
        + cache_write * pricing["cache_write"] / 1_000_000
    )
    return inp, out, cache_read, cache_write, cost


def detect_ai_tools() -> list[str]:
    """Detect which AI coding tools have local data.

    Returns a list of tool names with available cost data.
    Roadmap: Cursor, Copilot, Windsurf, Cody.
    """
    tools = []
    if PROJECTS_DIR.exists():
        tools.append("claude-code")

    # Future: detect other tools
    # cursor_dir = Path.home() / ".cursor" / "usage"
    # copilot_dir = Path.home() / ".copilot" / "usage"
    # windsurf_dir = Path.home() / ".windsurf" / "usage"

    return tools


def load_all_costs() -> list[MessageCost]:
    """Load all message costs from Claude session JSONL files."""
    if not PROJECTS_DIR.exists():
        return []

    messages: list[MessageCost] = []

    for project_dir in PROJECTS_DIR.iterdir():
        if not project_dir.is_dir():
            continue

        project_name = _parse_project_name(project_dir.name)

        for jsonl_file in project_dir.glob("*.jsonl"):
            try:
                real_name_found = False
                with open(jsonl_file) as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            data = json.loads(line)
                        except json.JSONDecodeError:
                            continue

                        # Try to get real project name from cwd field
                        if not real_name_found:
                            cwd = data.get("cwd", "")
                            if cwd:
                                project_name = Path(cwd).name
                                real_name_found = True

                        if data.get("type") != "assistant":
                            continue

                        msg = data.get("message", {})
                        usage = msg.get("usage")
                        if not usage:
                            continue

                        model = msg.get("model", "unknown")
                        timestamp_str = data.get("timestamp", "")

                        try:
                            ts = datetime.fromisoformat(
                                timestamp_str.replace("Z", "+00:00")
                            )
                        except (ValueError, AttributeError):
                            ts = datetime.now(tz=timezone.utc)

                        inp, out, cr, cw, cost = _calc_cost(usage, model)

                        messages.append(MessageCost(
                            timestamp=ts,
                            project=project_name,
                            model=model,
                            input_tokens=inp,
                            output_tokens=out,
                            cache_read_tokens=cr,
                            cache_write_tokens=cw,
                            cost_usd=cost,
                        ))
            except (OSError, IOError):
                continue

    messages.sort(key=lambda m: m.timestamp)
    return messages


def summarize_costs(messages: list[MessageCost]) -> CostSummary:
    """Aggregate message costs into a summary."""
    now = datetime.now(tz=timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=now.weekday())
    month_start = today_start.replace(day=1)

    # Per-project aggregation
    proj_data: dict[str, dict] = defaultdict(lambda: {
        "cost": 0.0, "messages": 0,
        "tokens_in": 0, "tokens_out": 0,
        "cache_read": 0, "cache_write": 0,
        "models": set(),
        "cost_today": 0.0, "cost_week": 0.0, "cost_month": 0.0,
        "daily": defaultdict(float),
    })

    # Global daily costs for sparkline
    daily: dict[str, float] = defaultdict(float)

    # Model breakdown
    model_data: dict[str, dict] = defaultdict(lambda: {
        "cost": 0.0, "messages": 0, "tokens_in": 0, "tokens_out": 0,
    })

    # Weekday vs weekend
    weekday_daily: dict[str, float] = defaultdict(float)

    total_today = 0.0
    total_week = 0.0
    total_month = 0.0
    total_cost = 0.0

    for m in messages:
        p = proj_data[m.project]
        p["cost"] += m.cost_usd
        p["messages"] += 1
        p["tokens_in"] += m.input_tokens
        p["tokens_out"] += m.output_tokens
        p["cache_read"] += m.cache_read_tokens
        p["cache_write"] += m.cache_write_tokens
        p["models"].add(m.model)
        total_cost += m.cost_usd

        day_key = m.timestamp.strftime("%Y-%m-%d")
        daily[day_key] += m.cost_usd
        p["daily"][day_key] += m.cost_usd

        # Model breakdown
        md = model_data[m.model]
        md["cost"] += m.cost_usd
        md["messages"] += 1
        md["tokens_in"] += m.input_tokens
        md["tokens_out"] += m.output_tokens

        if m.timestamp >= today_start:
            p["cost_today"] += m.cost_usd
            total_today += m.cost_usd
        if m.timestamp >= week_start:
            p["cost_week"] += m.cost_usd
            total_week += m.cost_usd
        if m.timestamp >= month_start:
            p["cost_month"] += m.cost_usd
            total_month += m.cost_usd

    # Compute per-project sparklines (last 14 days)
    recent_day_keys = []
    for i in range(13, -1, -1):
        recent_day_keys.append((now - timedelta(days=i)).strftime("%Y-%m-%d"))

    project_costs = []
    for name, d in sorted(proj_data.items(), key=lambda x: -x[1]["cost"]):
        proj_daily = tuple(
            (dk, d["daily"].get(dk, 0.0)) for dk in recent_day_keys
        )
        project_costs.append(ProjectCost(
            name=name,
            total_cost=d["cost"],
            total_messages=d["messages"],
            total_tokens_in=d["tokens_in"],
            total_tokens_out=d["tokens_out"],
            total_cache_read=d["cache_read"],
            total_cache_write=d["cache_write"],
            models_used=frozenset(d["models"]),
            cost_today=d["cost_today"],
            cost_this_week=d["cost_week"],
            cost_this_month=d["cost_month"],
            daily_costs=proj_daily,
        ))

    # Global sparkline
    recent_days = tuple(
        (dk, daily.get(dk, 0.0)) for dk in recent_day_keys
    )

    # Model breakdown sorted by cost descending
    model_breakdown = tuple(sorted(
        (
            ModelCost(
                model=model,
                cost=md["cost"],
                messages=md["messages"],
                tokens_in=md["tokens_in"],
                tokens_out=md["tokens_out"],
            )
            for model, md in model_data.items()
        ),
        key=lambda mc: mc.cost,
        reverse=True,
    ))

    # Weekday vs weekend spending
    weekday_cost = 0.0
    weekend_cost = 0.0
    weekday_days_set: set[str] = set()
    weekend_days_set: set[str] = set()
    for day_str, cost in daily.items():
        try:
            dt = datetime.strptime(day_str, "%Y-%m-%d")
            if dt.weekday() < 5:
                weekday_cost += cost
                weekday_days_set.add(day_str)
            else:
                weekend_cost += cost
                weekend_days_set.add(day_str)
        except ValueError:
            pass

    all_daily = tuple(sorted(daily.items()))

    return CostSummary(
        projects=tuple(project_costs),
        total_cost=total_cost,
        total_messages=len(messages),
        cost_today=total_today,
        cost_this_week=total_week,
        cost_this_month=total_month,
        daily_costs=recent_days,
        all_daily_costs=all_daily,
        model_breakdown=model_breakdown,
        weekday_cost=weekday_cost,
        weekend_cost=weekend_cost,
        weekday_days=len(weekday_days_set),
        weekend_days=len(weekend_days_set),
    )
