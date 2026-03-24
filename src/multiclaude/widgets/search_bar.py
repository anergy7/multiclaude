"""Fuzzy search bar for filtering projects — triggered by / key."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Input, Label


def fuzzy_match(query: str, text: str) -> tuple[bool, int]:
    """Simple fuzzy matching — returns (matched, score).

    Higher score = better match. Consecutive matches score higher.
    """
    query_lower = query.lower()
    text_lower = text.lower()

    # Exact substring match gets highest score
    if query_lower in text_lower:
        return True, 1000 - text_lower.index(query_lower)

    # Character-by-character fuzzy match
    qi = 0
    score = 0
    last_match_pos = -2

    for ti, char in enumerate(text_lower):
        if qi < len(query_lower) and char == query_lower[qi]:
            # Consecutive match bonus
            if ti == last_match_pos + 1:
                score += 10
            else:
                score += 1
            last_match_pos = ti
            qi += 1

    if qi == len(query_lower):
        return True, score
    return False, 0


class SearchBar(Widget):
    """Inline search bar for fuzzy filtering."""

    DEFAULT_CSS = """
    SearchBar {
        dock: top;
        height: 3;
        background: $surface;
        border-bottom: solid $accent-darken-2;
        padding: 0 1;
        display: none;
    }
    SearchBar.visible {
        display: block;
    }
    SearchBar Input {
        width: 1fr;
        background: $background;
        border: round $accent-darken-2;
    }
    SearchBar Input:focus {
        border: round $accent;
    }
    SearchBar .search-icon {
        color: $accent;
        width: 3;
    }
    """

    class SearchChanged(Message):
        def __init__(self, query: str) -> None:
            super().__init__()
            self.query = query

    class SearchClosed(Message):
        pass

    def compose(self) -> ComposeResult:
        yield Label("🔍", classes="search-icon")
        yield Input(placeholder="Search projects...", id="search-input")

    def show(self) -> None:
        self.add_class("visible")
        try:
            self.query_one("#search-input", Input).focus()
        except Exception:
            pass

    def hide(self) -> None:
        self.remove_class("visible")
        try:
            inp = self.query_one("#search-input", Input)
            inp.value = ""
        except Exception:
            pass
        self.post_message(self.SearchChanged(""))
        self.post_message(self.SearchClosed())

    def on_input_changed(self, event: Input.Changed) -> None:
        self.post_message(self.SearchChanged(event.value))

    def on_input_submitted(self, event: Input.Submitted) -> None:
        # Enter closes search and keeps filter
        self.remove_class("visible")
        self.post_message(self.SearchClosed())

    def on_key(self, event) -> None:
        if event.key == "escape":
            self.hide()
            event.prevent_default()
            event.stop()
