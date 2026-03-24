"""MultiClaude — See how much your AI coding really costs.

Cost dashboard first, session management second.
Zero config. Reads local Claude data. No API calls.
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Grid, Horizontal, Vertical, VerticalScroll
from textual.screen import ModalScreen
from textual.widgets import Input, Label

from multiclaude.config import AppConfig
from multiclaude.costs import load_all_costs, summarize_costs, CostSummary
from multiclaude.discovery import discover_projects
from multiclaude.git import get_git_info
from multiclaude.models.project import GitInfo, Project, SessionStatus
from multiclaude.output_parser import AgentEvent, EventType
from multiclaude.session import CostTracker, SessionManager
from multiclaude.widgets.activity_feed import ActivityFeed
from multiclaude.widgets.cost_dashboard import CostDashboard
from multiclaude.widgets.search_bar import SearchBar, fuzzy_match
from multiclaude.widgets.session_view import SessionView
from multiclaude.widgets.status_card import AddCard, StatusCard
from multiclaude.widgets.status_footer import StatusFooter


# ── Modals ──────────────────────────────────────────────────────────────


class AddProjectScreen(ModalScreen[str | None]):
    DEFAULT_CSS = """
    AddProjectScreen { align: center middle; }
    #add-dialog {
        width: 64; height: 9;
        border: round $accent; background: $surface; padding: 1 2;
    }
    #add-dialog .hint { color: $text-muted; margin-top: 1; }
    """
    BINDINGS = [Binding("escape", "cancel", "Cancel")]

    def compose(self) -> ComposeResult:
        with Vertical(id="add-dialog"):
            yield Label("[bold]Add Project[/]")
            yield Input(placeholder="~/path/to/project", id="path-input")
            yield Label("[dim]Enter to add · Escape to cancel[/]", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        path = event.value.strip()
        if not path:
            self.dismiss(None)
            return
        expanded = str(Path(path).expanduser().resolve())
        if Path(expanded).is_dir():
            self.dismiss(expanded)
        else:
            self.notify(f"Not found: {expanded}", severity="error")
            self.query_one("#path-input", Input).value = ""

    def action_cancel(self) -> None:
        self.dismiss(None)


class HelpScreen(ModalScreen[None]):
    DEFAULT_CSS = """
    HelpScreen { align: center middle; }
    #help-dialog {
        width: 56; height: 22;
        border: round $accent; background: $surface; padding: 2 3;
    }
    """
    BINDINGS = [
        Binding("escape", "close"),
        Binding("question_mark", "close"),
    ]

    def compose(self) -> ComposeResult:
        with Vertical(id="help-dialog"):
            yield Label("[bold]⬡ MultiClaude[/] — Keyboard Shortcuts\n")
            yield Label("[bold $accent]Dashboard[/]")
            yield Label("  ↑↓ ←→     Navigate cards")
            yield Label("  Enter      Open session detail")
            yield Label("  Escape     Back to dashboard")
            yield Label("  /          Search projects\n")
            yield Label("[bold $accent]Sessions[/]")
            yield Label("  a          Add project")
            yield Label("  s          Stop current session")
            yield Label("  r          Refresh git status\n")
            yield Label("[bold $accent]General[/]")
            yield Label("  ?          This help")
            yield Label("  q          Quit\n")
            yield Label("[dim]Escape to close[/]")

    def action_close(self) -> None:
        self.dismiss(None)


class SendMessageScreen(ModalScreen[str | None]):
    """Quick message modal — send a prompt to an agent without leaving dashboard."""

    DEFAULT_CSS = """
    SendMessageScreen { align: center middle; }
    #msg-dialog {
        width: 72; height: 9;
        border: round $accent; background: $surface; padding: 1 2;
    }
    #msg-dialog .hint { color: $text-muted; margin-top: 1; }
    """
    BINDINGS = [Binding("escape", "cancel")]

    def __init__(self, project_name: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self._project_name = project_name

    def compose(self) -> ComposeResult:
        with Vertical(id="msg-dialog"):
            yield Label(f"[bold]Send to {self._project_name}[/]")
            yield Input(placeholder="What should Claude do?", id="msg-input")
            yield Label("[dim]Enter to send · Escape to cancel[/]", classes="hint")

    def on_input_submitted(self, event: Input.Submitted) -> None:
        text = event.value.strip()
        self.dismiss(text if text else None)

    def action_cancel(self) -> None:
        self.dismiss(None)


# ── Main App ────────────────────────────────────────────────────────────


class MultiClaudeApp(App):
    """Dashboard-first interface for monitoring AI coding agents."""

    TITLE = "⬡ MultiClaude"
    CSS_PATH = "multiclaude.tcss"

    CSS = """
    Screen { background: $background; }
    """

    BINDINGS = [
        Binding("c", "show_costs", "Costs", show=True),
        Binding("p", "show_projects", "Projects", show=True),
        Binding("slash", "search", show=False),
        Binding("a", "add_project", show=False),
        Binding("r", "refresh", show=False),
        Binding("s", "stop_session", show=False),
        Binding("question_mark", "help", "Help", show=True),
        Binding("q", "quit_app", "Quit", show=True),
        Binding("escape", "back", show=False),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._config = AppConfig.load()
        self._sessions = SessionManager(self._config.claude_binary)
        self._projects: dict[str, Project] = {}
        self._all_projects: dict[str, Project] = {}
        self._activities: dict[str, str] = {}  # path -> current activity text
        self._active_detail: str | None = None  # path of project in detail view
        self._view = "costs"  # "costs", "projects", "detail"
        self._cost_summary: CostSummary | None = None

    def compose(self) -> ComposeResult:
        # Header
        with Horizontal(id="header-bar"):
            yield Label("[bold]⬡ MultiClaude[/]", id="header-title")
            yield Label("", id="header-cost")

        yield SearchBar(id="search-bar")

        # Cost dashboard (primary view)
        yield Vertical(id="cost-view")

        # Projects view (cards + activity feed)
        with Vertical(id="main-area"):
            yield VerticalScroll(id="card-area")
            yield ActivityFeed(id="activity-feed")

        # Detail view (session chat)
        yield SessionView(project=None, id="detail-view")

        # Footer
        yield StatusFooter(context="global", id="status-footer")

    async def on_mount(self) -> None:
        # Show only cost view initially
        self.query_one("#main-area").display = False
        self.query_one("#detail-view").display = False

        # Load and display costs immediately (instant value!)
        self.notify("⬡ Loading your AI coding costs...", timeout=2)
        messages = load_all_costs()
        self._cost_summary = summarize_costs(messages)

        cost_view = self.query_one("#cost-view", Vertical)
        dashboard = CostDashboard(self._cost_summary, id="cost-dashboard")
        cost_view.mount(dashboard)

        total = self._cost_summary.total_cost
        today = self._cost_summary.cost_today
        self.query_one("#header-cost", Label).update(
            f"[green]Today ${today:.2f}[/]  │  Total ${total:,.2f}"
        )

        discovered = await discover_projects(extra_dirs=self._config.projects)

        for dp in discovered:
            path_str = str(dp.path)
            try:
                git_info = await get_git_info(dp.path)
            except Exception:
                git_info = GitInfo()
            self._projects[path_str] = Project(
                name=dp.name, path=dp.path, git_info=git_info,
            )

        for cfg_path in self._config.projects:
            if cfg_path not in self._projects:
                p = Path(cfg_path)
                if p.exists():
                    try:
                        git_info = await get_git_info(p)
                    except Exception:
                        git_info = GitInfo()
                    self._projects[cfg_path] = Project(
                        name=p.name, path=p, git_info=git_info,
                    )

        self._all_projects = dict(self._projects)
        self._rebuild_cards()
        self._update_header()

        n = len(self._projects)
        if n > 0:
            self.notify(f"Found {n} projects", timeout=3)
        else:
            self.notify("No projects. Press [bold]a[/] to add.", timeout=5)

        self.set_interval(30, self._poll_git_status)
        self.set_interval(3, self._update_header)

    # ── Card management ──

    def _rebuild_cards(self) -> None:
        """Rebuild the card grid from current projects."""
        try:
            area = self.query_one("#card-area", VerticalScroll)
            area.remove_children()
        except Exception:
            return

        grid = Grid(id="card-grid")
        area.mount(grid)

        for path, project in self._projects.items():
            session = self._sessions.get_session(path)
            cost = session.cost if session else None
            activity = self._activities.get(path, "")
            card = StatusCard(
                project=project,
                cost=cost,
                activity=activity,
                id=f"card-{project.name}",
            )
            grid.mount(card)

        # Add the "+ Add" card
        grid.mount(AddCard(id="add-card"))

    def _update_cards(self) -> None:
        """Update existing cards without full rebuild."""
        for path, project in self._projects.items():
            try:
                card = self.query_one(f"#card-{project.name}", StatusCard)
                session = self._sessions.get_session(path)
                cost = session.cost if session else None
                activity = self._activities.get(path, "")
                card.refresh_data(project, cost, activity)
            except Exception:
                pass

    def _update_header(self) -> None:
        """Update header with total cost and active count."""
        try:
            cost = self._sessions.total_cost
            active = self._sessions.active_count
            parts = []
            if active > 0:
                parts.append(f"[green]● {active} active[/]")
            if cost > 0:
                if cost < 0.01:
                    parts.append(f"💰 ${cost:.4f}")
                else:
                    parts.append(f"💰 ${cost:.2f}")
            else:
                parts.append(f"[dim]{len(self._all_projects)} projects[/]")

            self.query_one("#header-cost", Label).update("  ".join(parts))
        except Exception:
            pass

    async def _poll_git_status(self) -> None:
        for path, project in list(self._all_projects.items()):
            try:
                git_info = await get_git_info(project.path)
                updated = project.with_git_info(git_info)
                self._all_projects[path] = updated
                if path in self._projects:
                    self._projects[path] = updated
            except Exception:
                pass
        self._update_cards()

    # ── Actions ──

    def action_search(self) -> None:
        if self._view == "detail":
            return
        self.query_one("#search-bar", SearchBar).show()

    def action_add_project(self) -> None:
        self.push_screen(AddProjectScreen(), self._on_project_added)

    def _on_project_added(self, result: str | None) -> None:
        if result is None:
            return
        self._config = self._config.add_project(result)
        self._config.save()
        asyncio.create_task(self._add_and_refresh(result))

    async def _add_and_refresh(self, path: str) -> None:
        p = Path(path)
        try:
            git_info = await get_git_info(p)
        except Exception:
            git_info = GitInfo()
        project = Project(name=p.name, path=p, git_info=git_info)
        self._all_projects[path] = project
        self._projects[path] = project
        self._rebuild_cards()
        self.notify(f"Added: {p.name}")

    async def action_refresh(self) -> None:
        self.notify("Refreshing...")
        await self._poll_git_status()

    async def action_stop_session(self) -> None:
        target = self._active_detail
        if target:
            await self._sessions.stop_session(target)
            project = self._all_projects.get(target)
            if project:
                updated = project.with_status(SessionStatus.STOPPED)
                self._all_projects[target] = updated
                if target in self._projects:
                    self._projects[target] = updated
                self._update_cards()
            self.notify("Session stopped")

    def action_help(self) -> None:
        self.push_screen(HelpScreen())

    def action_show_costs(self) -> None:
        """Switch to cost dashboard view."""
        self._set_view("costs")

    def action_show_projects(self) -> None:
        """Switch to projects view."""
        self._set_view("projects")

    def action_back(self) -> None:
        """Go back: detail → projects → costs."""
        if self._view == "detail":
            self._set_view("projects")
        elif self._view == "projects":
            self._set_view("costs")
        else:
            try:
                self.query_one("#search-bar", SearchBar).hide()
            except Exception:
                pass

    async def action_quit_app(self) -> None:
        await self._sessions.stop_all()
        self.exit()

    # ── View switching ──

    def _set_view(self, view: str) -> None:
        """Switch between costs, projects, and detail views."""
        self._view = view
        self.query_one("#cost-view").display = view == "costs"
        self.query_one("#main-area").display = view == "projects"
        self.query_one("#detail-view").display = view == "detail"

        if view == "costs":
            self.query_one("#status-footer", StatusFooter).set_context("global")
            # Refresh cost data
            if self._cost_summary:
                try:
                    self.query_one("#header-cost", Label).update(
                        f"[green]Today ${self._cost_summary.cost_today:.2f}[/]  │  "
                        f"Total ${self._cost_summary.total_cost:,.2f}"
                    )
                except Exception:
                    pass
        elif view == "projects":
            self.query_one("#status-footer", StatusFooter).set_context("global")
            self._update_cards()
        elif view == "detail":
            self.query_one("#status-footer", StatusFooter).set_context("session")

    async def _show_detail(self, path: str) -> None:
        """Switch to detail view for a specific project."""
        project = self._projects.get(path) or self._all_projects.get(path)
        if not project:
            return

        self._active_detail = path

        # Replace detail view
        old = self.query_one("#detail-view", SessionView)
        old.remove()
        new_view = SessionView(project=project, id="detail-view")
        self.mount(new_view, before=self.query_one("#status-footer"))

        self._set_view("detail")

        # Ensure session is running
        await self._ensure_session(path, project)

        try:
            new_view.query_one("#session-input", Input).focus()
        except Exception:
            pass

    async def _ensure_session(self, path: str, project: Project) -> None:
        session = self._sessions.get_session(path)
        if session is None or not session.is_alive:
            session = self._sessions.get_or_create(path)
            session.set_callbacks(
                on_event=lambda evt, p=path: self._on_agent_event(p, evt),
                on_raw_output=lambda text, p=path: self._on_raw_output(p, text),
                on_status_change=lambda st, p=path: self._on_status_change(p, st),
            )
            await session.start()

            updated = project.with_status(SessionStatus.WAITING)
            self._all_projects[path] = updated
            if path in self._projects:
                self._projects[path] = updated
            self._update_cards()

    # ── Search ──

    def on_search_bar_search_changed(self, event: SearchBar.SearchChanged) -> None:
        query = event.query.strip()
        if not query:
            self._projects = dict(self._all_projects)
        else:
            filtered = {}
            for path, project in self._all_projects.items():
                matched, _ = fuzzy_match(query, project.name)
                if not matched:
                    matched, _ = fuzzy_match(query, str(project.path))
                if matched:
                    filtered[path] = project
            self._projects = filtered
        self._rebuild_cards()

    def on_search_bar_search_closed(self, event: SearchBar.SearchClosed) -> None:
        pass

    # ── Card click handlers ──

    async def on_status_card_clicked(self, event: StatusCard.Clicked) -> None:
        """Open a project — show send message modal or detail view."""
        path = event.project_path
        project = self._projects.get(path) or self._all_projects.get(path)
        if not project:
            return

        session = self._sessions.get_session(path)

        if session and session.is_alive:
            # Already running — open detail view
            await self._show_detail(path)
        else:
            # Not running — quick-start with a message
            self.push_screen(
                SendMessageScreen(project.name),
                lambda msg, p=path, proj=project: asyncio.create_task(
                    self._start_with_message(p, proj, msg)
                ),
            )

    async def _start_with_message(
        self, path: str, project: Project, message: str | None
    ) -> None:
        if message is None:
            return

        await self._ensure_session(path, project)

        # Send the message
        session = self._sessions.get_session(path)
        if session:
            await session.send(message)

        # Switch to detail view
        await self._show_detail(path)

    def on_add_card_clicked(self, event: AddCard.Clicked) -> None:
        self.action_add_project()

    # ── Session event routing ──

    def _on_agent_event(self, project_path: str, event: AgentEvent) -> None:
        project = self._all_projects.get(project_path)
        if not project:
            return

        # Update activity text for cards
        if event.event_type in (EventType.TOOL_USE, EventType.TEXT, EventType.SYSTEM):
            self._activities[project_path] = event.summary[:50]
            self.call_from_thread(self._update_cards)

        # Update cost
        if event.event_type == EventType.COST:
            self.call_from_thread(self._update_header)

        # Feed to activity feed (dashboard)
        try:
            feed = self.query_one("#activity-feed", ActivityFeed)
            self.call_from_thread(feed.add_event, project.name, event)
        except Exception:
            pass

        # Feed to detail view if open
        if self._view == "detail" and project_path == self._active_detail:
            try:
                view = self.query_one("#detail-view", SessionView)
                self.call_from_thread(view.append_event, event)
            except Exception:
                pass

    def _on_raw_output(self, project_path: str, text: str) -> None:
        # Update activity
        last_line = text.strip().split("\n")[-1][:50] if text.strip() else ""
        if last_line:
            self._activities[project_path] = last_line
            self.call_from_thread(self._update_cards)

        # Detail view
        if self._view == "detail" and project_path == self._active_detail:
            try:
                view = self.query_one("#detail-view", SessionView)
                self.call_from_thread(view.append_raw_output, text)
            except Exception:
                pass

    def _on_status_change(self, project_path: str, status: SessionStatus) -> None:
        project = self._all_projects.get(project_path)
        if project:
            updated = project.with_status(status)
            self._all_projects[project_path] = updated
            if project_path in self._projects:
                self._projects[project_path] = updated
            self.call_from_thread(self._update_cards)
            self.call_from_thread(self._update_header)

        if self._view == "detail" and project_path == self._active_detail:
            try:
                view = self.query_one("#detail-view", SessionView)
                self.call_from_thread(view.update_project, updated)
            except Exception:
                pass

    # ── Chat from detail view ──

    async def on_session_view_user_message(
        self, event: SessionView.UserMessage
    ) -> None:
        session = self._sessions.get_session(event.project_path)
        if session and session.is_alive:
            await session.send(event.text)
        else:
            self.notify("Session not active", severity="warning")


def main() -> None:
    app = MultiClaudeApp()
    app.run()


if __name__ == "__main__":
    main()
