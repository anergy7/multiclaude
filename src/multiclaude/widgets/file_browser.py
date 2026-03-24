"""File browser widget - shows project directory tree."""

from __future__ import annotations

from pathlib import Path

from textual.app import ComposeResult
from textual.message import Message
from textual.widget import Widget
from textual.widgets import DirectoryTree, Label


HIDDEN_DIRS = {
    ".git", "__pycache__", "node_modules", ".next", ".nuxt",
    "dist", "build", ".cache", ".tox", ".mypy_cache", ".ruff_cache",
    "venv", ".venv", "env", ".env",
}


class FilteredTree(DirectoryTree):
    """Directory tree that filters out common hidden/build directories."""

    def filter_paths(self, paths: list[Path]) -> list[Path]:
        return [
            p for p in paths
            if p.name not in HIDDEN_DIRS and not p.name.startswith(".")
        ]


class FileBrowser(Widget):
    """Sidebar file browser for a project."""

    DEFAULT_CSS = """
    FileBrowser {
        width: 30;
        border-right: solid $accent-darken-2;
        background: $surface;
    }
    FileBrowser .browser-header {
        text-style: bold;
        padding: 1 2;
        background: $surface;
        border-bottom: solid $accent-darken-2;
    }
    FileBrowser DirectoryTree {
        padding: 0 1;
    }
    """

    class FileSelected(Message):
        def __init__(self, path: Path) -> None:
            super().__init__()
            self.path = path

    def __init__(self, root: Path, **kwargs) -> None:
        super().__init__(**kwargs)
        self._root = root

    def compose(self) -> ComposeResult:
        yield Label(f"📁 {self._root.name}", classes="browser-header")
        yield FilteredTree(str(self._root))

    def on_directory_tree_file_selected(
        self, event: DirectoryTree.FileSelected
    ) -> None:
        self.post_message(self.FileSelected(Path(str(event.path))))
