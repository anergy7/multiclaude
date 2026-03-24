"""Multi-pane view - shows multiple chat panels side by side."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Horizontal
from textual.widget import Widget
from textual.widgets import Label

from multiclaude.models.project import Project
from multiclaude.widgets.chat_panel import ChatPanel


class MultiPane(Widget):
    """Side-by-side view of multiple Claude sessions."""

    DEFAULT_CSS = """
    MultiPane {
        height: 1fr;
    }
    MultiPane #pane-container {
        height: 1fr;
    }
    MultiPane #pane-container ChatPanel {
        width: 1fr;
    }
    MultiPane .empty-state {
        width: 1fr;
        height: 1fr;
        content-align: center middle;
        text-align: center;
        color: $text-muted;
    }
    """

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self._panels: dict[str, ChatPanel] = {}

    def compose(self) -> ComposeResult:
        with Horizontal(id="pane-container"):
            yield Label(
                "No active sessions.\n\n"
                "Press [bold]a[/] to add a project, then [bold]Enter[/] to open it.",
                classes="empty-state",
            )

    def add_panel(self, project: Project) -> ChatPanel:
        """Add a new chat panel for a project."""
        path_key = str(project.path)
        if path_key in self._panels:
            return self._panels[path_key]

        panel = ChatPanel(project, id=f"panel-{project.name}")
        self._panels[path_key] = panel

        container = self.query_one("#pane-container", Horizontal)

        # Remove empty state label if present
        for label in container.query(".empty-state"):
            label.remove()

        container.mount(panel)
        return panel

    def remove_panel(self, project_path: str) -> None:
        """Remove a chat panel."""
        panel = self._panels.pop(project_path, None)
        if panel:
            panel.remove()

        if not self._panels:
            container = self.query_one("#pane-container", Horizontal)
            container.mount(
                Label(
                    "No active sessions.\n\nPress [bold]a[/] to add a project.",
                    classes="empty-state",
                )
            )

    def get_panel(self, project_path: str) -> ChatPanel | None:
        return self._panels.get(project_path)

    @property
    def panel_count(self) -> int:
        return len(self._panels)
