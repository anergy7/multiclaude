"""Status card — compact project tile showing state at a glance.

Each card shows: status light, name, cost, current activity, git branch.
Designed for passive monitoring — understand everything without clicking.
"""

from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Label, Static

from multiclaude.models.project import Project, SessionStatus
from multiclaude.session import CostTracker


# Status → (color dot, border color class, label)
STATUS_DISPLAY = {
    SessionStatus.IDLE: ("⚪", "card--idle", "idle"),
    SessionStatus.RUNNING: ("🟢", "card--active", "active"),
    SessionStatus.WAITING: ("🟡", "card--waiting", "waiting"),
    SessionStatus.ERROR: ("🔴", "card--error", "error"),
    SessionStatus.STOPPED: ("⚫", "card--stopped", "stopped"),
}


class StatusCard(Widget):
    """A compact status card for one project/agent."""

    DEFAULT_CSS = """
    StatusCard {
        width: 1fr;
        height: 9;
        min-width: 20;
        border: round $accent-darken-3;
        padding: 1 2;
        margin: 0 0 1 0;
    }
    StatusCard:hover {
        background: $surface-lighten-1;
    }
    StatusCard:focus {
        border: round $accent;
    }
    StatusCard.card--active {
        border: round $success;
    }
    StatusCard.card--waiting {
        border: round $warning;
    }
    StatusCard.card--error {
        border: round $error;
    }

    StatusCard .card-row-top {
        height: 1;
    }
    StatusCard .card-name {
        text-style: bold;
        color: $text;
    }
    StatusCard .card-cost {
        dock: right;
        color: $success;
    }
    StatusCard .card-activity {
        color: $text-muted;
        margin-top: 1;
        height: 1;
    }
    StatusCard .card-branch {
        color: $accent;
        height: 1;
    }
    StatusCard .card-time {
        color: $text-disabled;
        height: 1;
    }
    """

    can_focus = True

    class Clicked(Message):
        def __init__(self, project_path: str) -> None:
            super().__init__()
            self.project_path = project_path

    def __init__(
        self,
        project: Project,
        cost: CostTracker | None = None,
        activity: str = "",
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._project = project
        self._cost = cost or CostTracker()
        self._activity = activity

    def compose(self) -> ComposeResult:
        p = self._project
        dot, css_class, status_label = STATUS_DISPLAY.get(
            p.session_status, ("⚪", "card--idle", "idle")
        )

        self.add_class(css_class)

        cost_text = self._cost.cost_display if self._cost.total_cost_usd > 0 else ""

        yield Label(f"{dot} [bold]{p.name}[/]", classes="card-name")
        yield Label(cost_text, classes="card-cost")

        activity_text = self._activity or status_label
        yield Label(activity_text, classes="card-activity")

        branch = p.git_info.branch
        dirty = f" +{p.git_info.dirty_files}" if p.git_info.dirty_files > 0 else ""
        if branch:
            yield Label(f"⎇ {branch}{dirty}", classes="card-branch")

    def on_click(self) -> None:
        self.post_message(self.Clicked(str(self._project.path)))

    def on_key(self, event) -> None:
        if event.key == "enter":
            self.post_message(self.Clicked(str(self._project.path)))

    def refresh_data(
        self,
        project: Project,
        cost: CostTracker | None = None,
        activity: str = "",
    ) -> None:
        """Update card data without full recompose."""
        self._project = project
        self._cost = cost or self._cost
        self._activity = activity

        # Remove old status classes, add new
        for cls in ("card--idle", "card--active", "card--waiting", "card--error", "card--stopped"):
            self.remove_class(cls)
        _, css_class, status_label = STATUS_DISPLAY.get(
            project.session_status, ("⚪", "card--idle", "idle")
        )
        self.add_class(css_class)

        dot = STATUS_DISPLAY.get(project.session_status, ("⚪", "", ""))[0]

        try:
            self.query_one(".card-name", Label).update(f"{dot} [bold]{project.name}[/]")
            cost_text = self._cost.cost_display if self._cost.total_cost_usd > 0 else ""
            self.query_one(".card-cost", Label).update(cost_text)
            self.query_one(".card-activity", Label).update(self._activity or status_label)
            branch = project.git_info.branch
            dirty = f" +{project.git_info.dirty_files}" if project.git_info.dirty_files > 0 else ""
            self.query_one(".card-branch", Label).update(f"⎇ {branch}{dirty}" if branch else "")
        except Exception:
            pass


class AddCard(Widget):
    """Placeholder card for adding a new project."""

    DEFAULT_CSS = """
    AddCard {
        width: 1fr;
        height: 9;
        min-width: 20;
        border: dashed $accent-darken-3;
        padding: 1 2;
        margin: 0 0 1 0;
        content-align: center middle;
        text-align: center;
    }
    AddCard:hover {
        border: dashed $accent;
        background: $surface-lighten-1;
    }
    AddCard:focus {
        border: dashed $accent;
    }
    """

    can_focus = True

    class Clicked(Message):
        pass

    def compose(self) -> ComposeResult:
        yield Label("[dim]＋ Add project[/]")

    def on_click(self) -> None:
        self.post_message(self.Clicked())

    def on_key(self, event) -> None:
        if event.key == "enter":
            self.post_message(self.Clicked())
