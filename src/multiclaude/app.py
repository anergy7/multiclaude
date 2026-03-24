"""MultiClaude — See how much your AI coding really costs.

Live dashboard mode. Auto-refreshes. Zero config.
One screen, one purpose: show where every dollar went.
"""

from __future__ import annotations

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import ModalScreen
from textual.widgets import Label

from multiclaude.costs import CostSummary, load_all_costs, summarize_costs
from multiclaude.widgets.cost_dashboard import CostDashboard
from multiclaude.widgets.status_footer import StatusFooter


# ── Help modal ────────────────────────────────────────────────────────


class HelpScreen(ModalScreen[None]):
    DEFAULT_CSS = """
    HelpScreen { align: center middle; }
    #help-dialog {
        width: 48; height: 14;
        border: round $accent; background: $surface; padding: 2 3;
    }
    """
    BINDINGS = [
        Binding("escape", "close"),
        Binding("question_mark", "close"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="help-dialog"):
            yield Label("[bold]⬡ MultiClaude[/] — Live Dashboard\n")
            yield Label("[bold $accent]Controls[/]")
            yield Label("  r          Refresh data now")
            yield Label("  ?          This help")
            yield Label("  q          Quit\n")
            yield Label("[dim]Data refreshes automatically every 30s[/]")
            yield Label("[dim]Escape to close[/]")

    def action_close(self) -> None:
        self.dismiss(None)


# ── Main App ──────────────────────────────────────────────────────────


class MultiClaudeApp(App):
    """Live cost dashboard — auto-refreshing, keyboard-driven."""

    TITLE = "⬡ MultiClaude"
    CSS_PATH = "multiclaude.tcss"

    CSS = """
    Screen { background: $background; }
    """

    BINDINGS = [
        Binding("r", "refresh", "Refresh", show=True),
        Binding("question_mark", "help", "Help", show=True),
        Binding("q", "quit_app", "Quit", show=True),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._summary: CostSummary | None = None

    def compose(self) -> ComposeResult:
        # Header
        with Vertical(id="header-bar"):
            yield Label("[bold]⬡ MultiClaude[/]", id="header-title")

        # Main cost view
        yield Vertical(id="cost-view")

        # Footer
        yield StatusFooter(context="global", id="status-footer")

    async def on_mount(self) -> None:
        self.notify("Loading your AI coding costs...", timeout=2)
        await self._load_and_display()
        self.set_interval(30, self._load_and_display)

    async def _load_and_display(self) -> None:
        """Load cost data and update the dashboard."""
        messages = load_all_costs()
        self._summary = summarize_costs(messages)

        cost_view = self.query_one("#cost-view", Vertical)
        cost_view.remove_children()
        dashboard = CostDashboard(self._summary, id="cost-dashboard")
        cost_view.mount(dashboard)

        # Update header with today's cost
        today = self._summary.cost_today
        total = self._summary.total_cost
        header = self.query_one("#header-title", Label)
        header.update(
            f"[bold]⬡ MultiClaude[/]  "
            f"[green]Today ${today:.2f}[/]  │  "
            f"Total ${total:,.2f}"
        )

    async def action_refresh(self) -> None:
        self.notify("Refreshing...", timeout=1)
        await self._load_and_display()

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_quit_app(self) -> None:
        self.exit()


def main() -> None:
    app = MultiClaudeApp()
    app.run()


if __name__ == "__main__":
    main()
