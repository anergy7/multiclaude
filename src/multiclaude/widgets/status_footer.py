"""Contextual status footer - shows relevant keyboard shortcuts."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label


HINTS = [
    ("r", "Refresh"),
    ("?", "Help"),
    ("q", "Quit"),
]


class StatusFooter(Widget):
    """Footer bar showing keyboard shortcuts."""

    DEFAULT_CSS = """
    StatusFooter {
        dock: bottom;
        height: 1;
        background: $accent-darken-3;
        color: $text;
        padding: 0 1;
    }
    """

    def __init__(self, context: str = "global", **kwargs) -> None:
        super().__init__(**kwargs)

    def compose(self) -> ComposeResult:
        parts = [f"[bold]{key}[/] {desc}" for key, desc in HINTS]
        yield Label("  ".join(parts), id="footer-hints")
