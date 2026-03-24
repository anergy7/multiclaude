"""Project list sidebar - lazygit-style navigation panel."""

from __future__ import annotations

import time

from textual.app import ComposeResult
from textual.binding import Binding
from textual.message import Message
from textual.reactive import reactive
from textual.widget import Widget
from textual.widgets import Label, ListItem, ListView, Static

from multiclaude.models.project import Project, SessionStatus


STATUS_ICONS = {
    SessionStatus.IDLE: ("○", "dim white"),
    SessionStatus.RUNNING: ("●", "green"),
    SessionStatus.WAITING: ("◉", "yellow"),
    SessionStatus.ERROR: ("✗", "red"),
    SessionStatus.STOPPED: ("■", "dim"),
}


class ProjectItem(ListItem):
    """A single project entry in the sidebar list."""

    DEFAULT_CSS = """
    ProjectItem {
        height: 3;
        padding: 0 1;
    }
    ProjectItem:hover {
        background: $surface-lighten-1;
    }
    ProjectItem.-highlight {
        background: $accent 20%;
    }
    """

    def __init__(self, project: Project, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project = project

    def compose(self) -> ComposeResult:
        p = self._project
        icon, color = STATUS_ICONS.get(p.session_status, ("?", "white"))
        branch = f" ⎇ {p.git_info.branch}" if p.git_info.branch else ""
        dirty = f" +{p.git_info.dirty_files}" if p.git_info.dirty_files > 0 else ""
        yield Label(f"[{color}]{icon}[/] [bold]{p.name}[/]{branch}[dim]{dirty}[/]")


class ProjectList(Widget):
    """Sidebar listing all discovered/configured projects."""

    DEFAULT_CSS = """
    ProjectList {
        width: 32;
        min-width: 24;
        max-width: 40;
        border-right: solid $accent-darken-3;
        background: $surface;
    }
    ProjectList .panel-title {
        text-style: bold;
        padding: 1 1 0 1;
        color: $text;
        background: $surface;
    }
    ProjectList .panel-count {
        padding: 0 1 1 1;
        color: $text-muted;
    }
    ProjectList ListView {
        height: 1fr;
        background: $surface;
    }
    ProjectList ListView:focus {
        border: none;
    }
    """

    class ProjectSelected(Message):
        def __init__(self, project_path: str) -> None:
            super().__init__()
            self.project_path = project_path

    def __init__(self, projects: list[Project], **kwargs) -> None:
        super().__init__(**kwargs)
        self._projects = list(projects)

    def compose(self) -> ComposeResult:
        active = sum(
            1 for p in self._projects
            if p.session_status in (SessionStatus.RUNNING, SessionStatus.WAITING)
        )
        yield Label("⬡ Projects", classes="panel-title")
        yield Label(
            f"  {len(self._projects)} total · {active} active",
            classes="panel-count",
        )
        yield ListView(
            *[ProjectItem(p) for p in self._projects],
            id="project-listview",
        )

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        item = event.item
        if isinstance(item, ProjectItem):
            self.post_message(
                self.ProjectSelected(str(item._project.path))
            )

    def update_projects(self, projects: list[Project]) -> None:
        self._projects = list(projects)
        try:
            listview = self.query_one("#project-listview", ListView)
            listview.clear()
            for p in projects:
                listview.append(ProjectItem(p))
            # Update counts
            active = sum(
                1 for p in projects
                if p.session_status in (SessionStatus.RUNNING, SessionStatus.WAITING)
            )
            count_label = self.query_one(".panel-count", Label)
            count_label.update(f"  {len(projects)} total · {active} active")
        except Exception:
            pass
