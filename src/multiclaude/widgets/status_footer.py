"""Contextual status footer - shows relevant keyboard shortcuts."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.widget import Widget
from textual.widgets import Label


GLOBAL_HINTS = [
    ("c", "Costs"),
    ("p", "Projects"),
    ("r", "Refresh"),
    ("a", "Add"),
    ("?", "Help"),
    ("q", "Quit"),
]

SESSION_HINTS = [
    ("Esc", "Back"),
    ("Tab", "Switch focus"),
    ("s", "Stop"),
    ("c", "Costs"),
    ("?", "Help"),
]


class StatusFooter(Widget):
    """Contextual footer bar showing current keyboard shortcuts."""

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
        self._context = context

    def compose(self) -> ComposeResult:
        yield Label(self._render_hints(), id="footer-hints")

    def _render_hints(self) -> str:
        hints_map = {
            "global": GLOBAL_HINTS,
            "session": SESSION_HINTS,
        }
        hints = hints_map.get(self._context, GLOBAL_HINTS)
        parts = []
        for key, desc in hints:
            parts.append(f"[bold]{key}[/] {desc}")
        return "  ".join(parts)

    def set_context(self, context: str) -> None:
        self._context = context
        try:
            label = self.query_one("#footer-hints", Label)
            label.update(self._render_hints())
        except Exception:
            pass
