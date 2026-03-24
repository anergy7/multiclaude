"""Chat panel widget - displays Claude session output and accepts input."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input, Label, RichLog, Static

from multiclaude.models.project import Project, SessionStatus


class ChatPanel(Widget):
    """A chat panel for a single Claude Code session."""

    DEFAULT_CSS = """
    ChatPanel {
        height: 1fr;
        border: round $accent;
    }
    ChatPanel .chat-header {
        dock: top;
        height: 3;
        background: $surface;
        padding: 0 2;
        border-bottom: solid $accent-darken-2;
    }
    ChatPanel .chat-header .header-title {
        text-style: bold;
        color: $text;
    }
    ChatPanel .chat-header .header-status {
        color: $text-muted;
        dock: right;
    }
    ChatPanel #chat-output {
        height: 1fr;
        padding: 0 1;
    }
    ChatPanel .chat-input-bar {
        dock: bottom;
        height: 3;
        padding: 0 1;
        background: $surface;
        border-top: solid $accent-darken-2;
    }
    ChatPanel .chat-input-bar Input {
        width: 1fr;
    }
    """

    class SendMessage(Message):
        def __init__(self, project_path: str, text: str) -> None:
            super().__init__()
            self.project_path = project_path
            self.text = text

    class ClosePanel(Message):
        def __init__(self, project_path: str) -> None:
            super().__init__()
            self.project_path = project_path

    def __init__(self, project: Project, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project = project

    def compose(self) -> ComposeResult:
        p = self._project
        with Vertical(classes="chat-header"):
            yield Label(f"◆ {p.name}", classes="header-title")
            yield Label(
                f"[{p.session_status.value}] ⎇ {p.git_info.branch}",
                classes="header-status",
            )

        yield RichLog(id="chat-output", highlight=True, markup=True, wrap=True)

        with Vertical(classes="chat-input-bar"):
            yield Input(
                placeholder=f"Message {p.name}...",
                id="chat-input",
            )

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        if not text:
            return
        event.input.clear()
        self._append_user_message(text)
        self.post_message(
            self.SendMessage(str(self._project.path), text)
        )

    def _append_user_message(self, text: str) -> None:
        log = self.query_one("#chat-output", RichLog)
        log.write(f"[bold cyan]You:[/] {text}")

    def append_output(self, text: str) -> None:
        """Append Claude's output to the chat log."""
        log = self.query_one("#chat-output", RichLog)
        for line in text.splitlines():
            if line.strip():
                log.write(line)

    def update_status(self, status: SessionStatus) -> None:
        self._project = self._project.with_status(status)
        header_status = self.query_one(".header-status", Label)
        header_status.update(
            f"[{status.value}] ⎇ {self._project.git_info.branch}"
        )
