"""Session view — structured display of Claude agent activity."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input, Label, RichLog, Static

from multiclaude.models.project import Project, SessionStatus
from multiclaude.output_parser import AgentEvent, EventType


# Map event types to display styles
EVENT_STYLES = {
    EventType.THINKING: ("dim italic", "💭"),
    EventType.TEXT: ("", ""),
    EventType.TOOL_USE: ("bold", ""),
    EventType.TOOL_RESULT: ("dim", ""),
    EventType.ERROR: ("bold red", "❌"),
    EventType.SYSTEM: ("dim cyan", "ℹ"),
    EventType.COST: ("dim green", ""),
}


class SessionView(Widget):
    """Main detail view for Claude session — shows structured events."""

    DEFAULT_CSS = """
    SessionView {
        height: 1fr;
        width: 1fr;
    }
    SessionView .session-header {
        height: 3;
        background: $surface;
        padding: 0 2;
        border-bottom: solid $accent-darken-3;
    }
    SessionView .session-title {
        text-style: bold;
        color: $text;
    }
    SessionView .session-meta {
        color: $text-muted;
    }
    SessionView .session-cost {
        dock: right;
        color: $success;
        padding: 0 2;
    }
    SessionView #session-log {
        height: 1fr;
        padding: 0 1;
        background: $background;
    }
    SessionView .session-input-area {
        dock: bottom;
        height: 3;
        background: $surface;
        border-top: solid $accent-darken-3;
        padding: 0 1;
    }
    SessionView .session-input-area Input {
        width: 1fr;
        background: $background;
        border: round $accent-darken-2;
    }
    SessionView .session-input-area Input:focus {
        border: round $accent;
    }
    SessionView .empty-state {
        width: 1fr;
        height: 1fr;
        content-align: center middle;
        text-align: center;
        color: $text-muted;
    }
    """

    class UserMessage(Message):
        def __init__(self, project_path: str, text: str) -> None:
            super().__init__()
            self.project_path = project_path
            self.text = text

    def __init__(self, project: Project | None = None, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project = project
        self._cost_display = ""

    def compose(self) -> ComposeResult:
        if self._project is None:
            yield Static(
                "[bold]⬡ MultiClaude[/]\n\n"
                "[dim]Select a project to begin.[/]\n\n"
                "  [bold]↑↓[/]    Navigate     [bold]Enter[/]  Open session\n"
                "  [bold]/[/]     Search       [bold]a[/]      Add project\n"
                "  [bold]?[/]     Help         [bold]q[/]      Quit\n",
                classes="empty-state",
            )
            return

        p = self._project
        with Vertical(classes="session-header"):
            yield Label(f"⬡ {p.name}", classes="session-title")
            branch = p.git_info.branch or "—"
            dirty = f" · {p.git_info.dirty_files} modified" if p.git_info.dirty_files else ""
            status_icon = "●" if p.session_status == SessionStatus.RUNNING else "○"
            yield Label(
                f"{status_icon} {p.session_status.value} · ⎇ {branch}{dirty}",
                classes="session-meta",
            )

        yield RichLog(
            id="session-log",
            highlight=True,
            markup=True,
            wrap=True,
            max_lines=10000,
        )

        with Vertical(classes="session-input-area"):
            yield Input(
                placeholder=f"❯ Message Claude in {p.name}...",
                id="session-input",
            )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text or self._project is None:
            return
        event.input.clear()
        self._log_user_message(text)
        self.post_message(self.UserMessage(str(self._project.path), text))

    def _log_user_message(self, text: str) -> None:
        try:
            log = self.query_one("#session-log", RichLog)
            log.write("")
            log.write(f"[bold cyan]❯ {text}[/]")
            log.write("")
        except Exception:
            pass

    def append_event(self, event: AgentEvent) -> None:
        """Display a structured agent event in the log."""
        try:
            log = self.query_one("#session-log", RichLog)
        except Exception:
            return

        style, _ = EVENT_STYLES.get(event.event_type, ("", ""))

        if event.event_type == EventType.TEXT:
            # Regular text output — show as-is
            for line in event.detail.splitlines():
                if line.strip():
                    log.write(line)

        elif event.event_type == EventType.TOOL_USE:
            # Tool use — show as structured card
            log.write(f"[bold yellow]{event.summary}[/]")

        elif event.event_type == EventType.THINKING:
            # Thinking — show dimmed
            log.write(f"[dim italic]{event.summary}[/]")

        elif event.event_type == EventType.ERROR:
            log.write(f"[bold red]{event.summary}[/]")

        elif event.event_type == EventType.COST:
            log.write(f"[dim green]{event.summary}[/]")
            self._cost_display = event.summary

        elif event.event_type == EventType.SYSTEM:
            log.write(f"[dim cyan]{event.summary}[/]")

    def append_raw_output(self, text: str) -> None:
        """Append raw text output (fallback for interactive mode)."""
        try:
            log = self.query_one("#session-log", RichLog)
            for line in text.splitlines():
                if line.strip():
                    log.write(line)
        except Exception:
            pass

    def update_project(self, project: Project) -> None:
        self._project = project
        try:
            meta = self.query_one(".session-meta", Label)
            branch = project.git_info.branch or "—"
            dirty = f" · {project.git_info.dirty_files} modified" if project.git_info.dirty_files else ""
            status_icon = "●" if project.session_status == SessionStatus.RUNNING else "○"
            meta.update(
                f"{status_icon} {project.session_status.value} · ⎇ {branch}{dirty}"
            )
        except Exception:
            pass
