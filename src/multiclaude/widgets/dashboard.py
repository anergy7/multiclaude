"""Dashboard view - shows all projects as tiles with status overview."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Grid, VerticalScroll
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Label, Static

from multiclaude.models.project import Project, SessionStatus


STATUS_STYLES = {
    SessionStatus.IDLE: ("○", "dim"),
    SessionStatus.RUNNING: ("⟳", "bold green"),
    SessionStatus.WAITING: ("◉", "bold yellow"),
    SessionStatus.ERROR: ("✗", "bold red"),
    SessionStatus.STOPPED: ("■", "dim red"),
}


class ProjectTile(Widget):
    """A single project tile on the dashboard."""

    DEFAULT_CSS = """
    ProjectTile {
        border: round $accent;
        padding: 1 2;
        height: auto;
        min-height: 7;
        margin: 0 1 1 0;
    }
    ProjectTile:hover {
        border: round $accent-lighten-2;
        background: $surface-lighten-1;
    }
    ProjectTile:focus {
        border: double $accent;
        background: $surface-lighten-1;
    }
    ProjectTile .tile-name {
        text-style: bold;
        color: $text;
    }
    ProjectTile .tile-path {
        color: $text-muted;
    }
    ProjectTile .tile-branch {
        color: $accent;
    }
    ProjectTile .tile-status {
        margin-top: 1;
    }
    ProjectTile .tile-message {
        color: $text-muted;
        max-width: 100%;
    }
    """

    can_focus = True

    class Selected(Message):
        def __init__(self, project_path: str) -> None:
            super().__init__()
            self.project_path = project_path

    def __init__(self, project: Project, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project = project

    def compose(self) -> ComposeResult:
        p = self._project
        icon, _ = STATUS_STYLES.get(p.session_status, ("?", ""))
        git = p.git_info

        yield Label(f"{icon} {p.name}", classes="tile-name")
        yield Label(str(p.path), classes="tile-path")

        branch_text = f"⎇ {git.branch}" if git.branch else ""
        dirty = f" +{git.dirty_files}" if git.dirty_files > 0 else ""
        sync = ""
        if git.ahead > 0:
            sync += f" ↑{git.ahead}"
        if git.behind > 0:
            sync += f" ↓{git.behind}"
        yield Label(f"{branch_text}{dirty}{sync}", classes="tile-branch")

        status_label = p.session_status.value.upper()
        yield Label(f"Session: {status_label}", classes="tile-status")

        if p.last_message:
            truncated = p.last_message[:60] + ("..." if len(p.last_message) > 60 else "")
            yield Label(truncated, classes="tile-message")

    def update_project(self, project: Project) -> None:
        self._project = project
        self.refresh(layout=True)

    def on_click(self) -> None:
        self.post_message(self.Selected(str(self._project.path)))

    def on_key(self, event) -> None:
        if event.key == "enter":
            self.post_message(self.Selected(str(self._project.path)))


class Dashboard(VerticalScroll):
    """Main dashboard showing all project tiles."""

    DEFAULT_CSS = """
    Dashboard {
        padding: 1 2;
    }
    Dashboard .dashboard-header {
        text-style: bold;
        color: $text;
        margin-bottom: 1;
        text-align: center;
    }
    Dashboard .dashboard-stats {
        color: $text-muted;
        text-align: center;
        margin-bottom: 1;
    }
    Dashboard #project-grid {
        grid-size: 2;
        grid-gutter: 1;
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("a", "add_project", "Add Project"),
        Binding("r", "refresh_all", "Refresh"),
    ]

    class AddProject(Message):
        pass

    class RefreshAll(Message):
        pass

    def __init__(self, projects: list[Project], **kwargs) -> None:
        super().__init__(**kwargs)
        self._projects = list(projects)

    def compose(self) -> ComposeResult:
        active = sum(
            1
            for p in self._projects
            if p.session_status in (SessionStatus.RUNNING, SessionStatus.WAITING)
        )
        yield Label("◆ MultiClaude", classes="dashboard-header")
        yield Label(
            f"{len(self._projects)} projects · {active} active sessions",
            classes="dashboard-stats",
        )
        with Grid(id="project-grid"):
            for project in self._projects:
                yield ProjectTile(project, id=f"tile-{project.name}")

    def update_projects(self, projects: list[Project]) -> None:
        self._projects = list(projects)
        grid = self.query_one("#project-grid", Grid)
        grid.remove_children()
        for project in projects:
            grid.mount(ProjectTile(project, id=f"tile-{project.name}"))

    def action_add_project(self) -> None:
        self.post_message(self.AddProject())

    def action_refresh_all(self) -> None:
        self.post_message(self.RefreshAll())
