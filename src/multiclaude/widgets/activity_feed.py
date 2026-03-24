"""Activity feed — unified timeline of all agent activity across projects.

The centerpiece view: see what every agent is doing without clicking anything.
Designed for passive monitoring — glance and understand.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label, RichLog, Static

from multiclaude.output_parser import AgentEvent, EventType


@dataclass(frozen=True)
class FeedEntry:
    """A single entry in the activity feed."""

    timestamp: float
    project_name: str
    event: AgentEvent

    @property
    def time_str(self) -> str:
        return time.strftime("%H:%M:%S", time.localtime(self.timestamp))

    @property
    def formatted(self) -> str:
        """Render as a single Rich-markup line for the feed."""
        t = self.time_str
        name = self.project_name

        event = self.event
        if event.event_type == EventType.TOOL_USE:
            return f"[dim]{t}[/]  [bold]{name}[/]  [yellow]{event.summary}[/]"
        elif event.event_type == EventType.TEXT:
            # Truncate long text
            text = event.detail.strip().replace("\n", " ")[:80]
            return f"[dim]{t}[/]  [bold]{name}[/]  {text}"
        elif event.event_type == EventType.THINKING:
            return f"[dim]{t}[/]  [bold]{name}[/]  [dim italic]{event.summary}[/]"
        elif event.event_type == EventType.ERROR:
            return f"[dim]{t}[/]  [bold]{name}[/]  [bold red]{event.summary}[/]"
        elif event.event_type == EventType.COST:
            return f"[dim]{t}[/]  [bold]{name}[/]  [green]{event.summary}[/]"
        elif event.event_type == EventType.SYSTEM:
            return f"[dim]{t}[/]  [bold]{name}[/]  [cyan]{event.summary}[/]"
        else:
            return f"[dim]{t}[/]  [bold]{name}[/]  {event.summary}"


@dataclass(frozen=True)
class ConflictAlert:
    """Warning when multiple agents touch the same directory."""

    projects: tuple[str, ...]
    directory: str
    timestamp: float

    @property
    def formatted(self) -> str:
        names = " + ".join(self.projects)
        return f"[bold red]⚠️  CONFLICT:[/] [bold]{names}[/] both editing [yellow]{self.directory}/[/]"


class ActivityFeed(Widget):
    """Scrolling activity feed showing all agent events."""

    DEFAULT_CSS = """
    ActivityFeed {
        height: 1fr;
        border-top: solid $accent-darken-3;
        background: $background;
    }
    ActivityFeed .feed-header {
        height: 1;
        background: $surface;
        padding: 0 2;
        color: $text-muted;
        text-style: bold;
    }
    ActivityFeed #feed-log {
        height: 1fr;
        padding: 0 1;
    }
    ActivityFeed .conflict-bar {
        height: auto;
        background: $error 15%;
        padding: 0 2;
        display: none;
    }
    ActivityFeed .conflict-bar.visible {
        display: block;
    }
    """

    MAX_ENTRIES = 500

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._entries: deque[FeedEntry] = deque(maxlen=self.MAX_ENTRIES)
        # Track recent file paths per project for conflict detection
        self._recent_paths: dict[str, set[str]] = {}  # project -> {dirs}
        self._conflicts: list[ConflictAlert] = []

    def compose(self) -> ComposeResult:
        yield Label("── What's happening ──", classes="feed-header")
        yield Static("", classes="conflict-bar", id="conflict-bar")
        yield RichLog(
            id="feed-log",
            highlight=True,
            markup=True,
            wrap=True,
            max_lines=200,
        )

    def add_event(self, project_name: str, event: AgentEvent) -> None:
        """Add an event to the feed."""
        # Skip noisy events
        if event.event_type == EventType.THINKING:
            return  # Don't show thinking in the feed, too noisy

        entry = FeedEntry(
            timestamp=time.time(),
            project_name=project_name,
            event=event,
        )
        self._entries.append(entry)

        try:
            log = self.query_one("#feed-log", RichLog)
            log.write(entry.formatted)
        except Exception:
            pass

        # Track file paths for conflict detection
        if event.file_path:
            self._track_path(project_name, event.file_path)

    def _track_path(self, project_name: str, file_path: str) -> None:
        """Track which directories each project is touching."""
        # Extract parent directory
        parts = file_path.replace("\\", "/").split("/")
        if len(parts) >= 2:
            directory = "/".join(parts[:-1])
        else:
            directory = "."

        if project_name not in self._recent_paths:
            self._recent_paths[project_name] = set()
        self._recent_paths[project_name].add(directory)

        # Check for conflicts
        self._check_conflicts(project_name, directory)

    def _check_conflicts(self, current_project: str, directory: str) -> None:
        """Detect if multiple projects are editing the same directory."""
        conflicting = []
        for proj, dirs in self._recent_paths.items():
            if proj != current_project and directory in dirs:
                conflicting.append(proj)

        if conflicting:
            alert = ConflictAlert(
                projects=(current_project, *tuple(conflicting)),
                directory=directory,
                timestamp=time.time(),
            )
            self._conflicts.append(alert)

            try:
                bar = self.query_one("#conflict-bar", Static)
                bar.update(alert.formatted)
                bar.add_class("visible")
            except Exception:
                pass

            # Also add to feed
            try:
                log = self.query_one("#feed-log", RichLog)
                log.write(alert.formatted)
            except Exception:
                pass

    def clear_conflicts(self) -> None:
        """Clear conflict alerts and path tracking."""
        self._recent_paths.clear()
        self._conflicts.clear()
        try:
            bar = self.query_one("#conflict-bar", Static)
            bar.remove_class("visible")
        except Exception:
            pass
