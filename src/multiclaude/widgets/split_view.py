"""Split view — show 2-4 sessions simultaneously in a grid."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Grid, Horizontal, Vertical
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input, Label, RichLog

from multiclaude.models.project import Project, SessionStatus
from multiclaude.output_parser import AgentEvent, EventType


class MiniSession(Widget):
    """Compact session panel for the split view."""

    DEFAULT_CSS = """
    MiniSession {
        height: 1fr;
        width: 1fr;
        border: round $accent-darken-3;
        margin: 0;
    }
    MiniSession:focus-within {
        border: round $accent;
    }
    MiniSession .mini-header {
        height: 2;
        background: $surface;
        padding: 0 1;
        border-bottom: solid $accent-darken-3;
    }
    MiniSession .mini-title {
        text-style: bold;
        color: $text;
    }
    MiniSession .mini-status {
        dock: right;
        color: $text-muted;
    }
    MiniSession #mini-log {
        height: 1fr;
        padding: 0 1;
        background: $background;
    }
    MiniSession .mini-input {
        dock: bottom;
        height: 3;
        padding: 0 1;
        background: $surface;
        border-top: solid $accent-darken-3;
    }
    MiniSession .mini-input Input {
        width: 1fr;
        background: $background;
        border: round $accent-darken-3;
    }
    MiniSession .mini-input Input:focus {
        border: round $accent;
    }
    """

    class SendMessage(Message):
        def __init__(self, project_path: str, text: str) -> None:
            super().__init__()
            self.project_path = project_path
            self.text = text

    def __init__(self, project: Project, panel_index: int, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project = project
        self._panel_index = panel_index

    def compose(self) -> ComposeResult:
        p = self._project
        status_icon = "●" if p.session_status == SessionStatus.RUNNING else "○"
        branch = p.git_info.branch or ""

        with Vertical(classes="mini-header"):
            yield Label(
                f"[{self._panel_index + 1}] {p.name}",
                classes="mini-title",
            )

        yield RichLog(
            id=f"mini-log-{self._panel_index}",
            highlight=True,
            markup=True,
            wrap=True,
            max_lines=2000,
        )

        with Vertical(classes="mini-input"):
            yield Input(
                placeholder=f"❯ {p.name}",
                id=f"mini-input-{self._panel_index}",
            )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        event.input.clear()
        self._log_user(text)
        self.post_message(self.SendMessage(str(self._project.path), text))

    def _log_user(self, text: str) -> None:
        try:
            log = self.query_one(f"#mini-log-{self._panel_index}", RichLog)
            log.write(f"[bold cyan]❯ {text}[/]")
        except Exception:
            pass

    def append_event(self, event: AgentEvent) -> None:
        try:
            log = self.query_one(f"#mini-log-{self._panel_index}", RichLog)
        except Exception:
            return

        if event.event_type == EventType.TEXT:
            for line in event.detail.splitlines():
                if line.strip():
                    log.write(line)
        elif event.event_type == EventType.TOOL_USE:
            log.write(f"[bold yellow]{event.summary}[/]")
        elif event.event_type == EventType.ERROR:
            log.write(f"[bold red]{event.summary}[/]")
        elif event.event_type == EventType.COST:
            log.write(f"[dim green]{event.summary}[/]")

    def append_raw(self, text: str) -> None:
        try:
            log = self.query_one(f"#mini-log-{self._panel_index}", RichLog)
            for line in text.splitlines():
                if line.strip():
                    log.write(line)
        except Exception:
            pass


class SplitView(Widget):
    """Grid layout showing 2-4 sessions side by side."""

    DEFAULT_CSS = """
    SplitView {
        height: 1fr;
        width: 1fr;
    }
    SplitView #split-grid-2 {
        grid-size: 2 1;
        height: 1fr;
    }
    SplitView #split-grid-4 {
        grid-size: 2 2;
        height: 1fr;
    }
    SplitView .empty-slot {
        height: 1fr;
        width: 1fr;
        border: dashed $accent-darken-3;
        content-align: center middle;
        text-align: center;
        color: $text-muted;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._panels: dict[str, MiniSession] = {}  # path -> panel
        self._panel_order: list[str] = []  # ordered list of paths

    def compose(self) -> ComposeResult:
        with Grid(id="split-grid-4"):
            for i in range(4):
                yield Label(
                    f"[dim]Slot {i + 1}\nSelect project to fill[/]",
                    classes="empty-slot",
                    id=f"empty-slot-{i}",
                )

    def add_session(self, project: Project) -> MiniSession | None:
        """Add a project to the next available slot."""
        path = str(project.path)
        if path in self._panels:
            return self._panels[path]

        if len(self._panel_order) >= 4:
            return None  # All slots full

        index = len(self._panel_order)
        panel = MiniSession(project, index)
        self._panels[path] = panel
        self._panel_order.append(path)

        # Replace the empty slot
        try:
            grid = self.query_one("#split-grid-4", Grid)
            empty = self.query_one(f"#empty-slot-{index}", Label)
            empty.remove()
            grid.mount(panel, before=index if index < len(grid.children) else None)
        except Exception:
            try:
                grid = self.query_one("#split-grid-4", Grid)
                grid.mount(panel)
            except Exception:
                pass

        return panel

    def remove_session(self, project_path: str) -> None:
        panel = self._panels.pop(project_path, None)
        if panel:
            self._panel_order = [p for p in self._panel_order if p != project_path]
            panel.remove()

    def get_panel(self, project_path: str) -> MiniSession | None:
        return self._panels.get(project_path)

    def focus_panel(self, index: int) -> None:
        """Focus the input of panel at given index (0-3)."""
        if index < len(self._panel_order):
            path = self._panel_order[index]
            panel = self._panels.get(path)
            if panel:
                try:
                    inp = panel.query_one(f"#mini-input-{index}", Input)
                    inp.focus()
                except Exception:
                    pass

    @property
    def panel_count(self) -> int:
        return len(self._panels)
