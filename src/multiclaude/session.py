"""Claude Code session manager — supports structured JSON streaming."""

from __future__ import annotations

import asyncio
import os
import signal
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from multiclaude.models.project import SessionStatus
from multiclaude.output_parser import AgentEvent, EventType, parse_stream_event


@dataclass(frozen=True)
class CostTracker:
    """Immutable cost tracking for a session."""

    total_tokens_in: int = 0
    total_tokens_out: int = 0
    total_cost_usd: float = 0.0
    message_count: int = 0

    def add(self, tokens_in: int, tokens_out: int, cost: float) -> CostTracker:
        return CostTracker(
            total_tokens_in=self.total_tokens_in + tokens_in,
            total_tokens_out=self.total_tokens_out + tokens_out,
            total_cost_usd=self.total_cost_usd + cost,
            message_count=self.message_count + 1,
        )

    @property
    def total_tokens(self) -> int:
        return self.total_tokens_in + self.total_tokens_out

    @property
    def cost_display(self) -> str:
        if self.total_cost_usd < 0.01:
            return f"${self.total_cost_usd:.4f}"
        return f"${self.total_cost_usd:.2f}"


@dataclass
class Session:
    """Manages a single Claude Code CLI subprocess with structured output."""

    project_path: Path
    claude_binary: str = "claude"
    status: SessionStatus = SessionStatus.IDLE
    cost: CostTracker = field(default_factory=CostTracker)
    events: list[AgentEvent] = field(default_factory=list)
    _process: asyncio.subprocess.Process | None = None
    _on_event: Callable[[AgentEvent], None] | None = None
    _on_status_change: Callable[[SessionStatus], None] | None = None
    _on_raw_output: Callable[[str], None] | None = None
    _read_task: asyncio.Task | None = None
    _pending_prompt: str | None = None

    def set_callbacks(
        self,
        on_event: Callable[[AgentEvent], None] | None = None,
        on_status_change: Callable[[SessionStatus], None] | None = None,
        on_raw_output: Callable[[str], None] | None = None,
    ) -> None:
        self._on_event = on_event
        self._on_status_change = on_status_change
        self._on_raw_output = on_raw_output

    def _set_status(self, status: SessionStatus) -> None:
        self.status = status
        if self._on_status_change:
            self._on_status_change(status)

    async def start(self) -> None:
        """Start an interactive Claude Code session."""
        if self._process is not None:
            return

        env = os.environ.copy()
        env["TERM"] = "dumb"
        env["NO_COLOR"] = "1"

        self._process = await asyncio.create_subprocess_exec(
            self.claude_binary,
            "--verbose",
            cwd=str(self.project_path),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            env=env,
        )
        self._set_status(SessionStatus.WAITING)
        self._read_task = asyncio.create_task(self._read_output())

    async def send_structured(self, prompt: str) -> None:
        """Send a prompt using stream-json mode for structured output.

        This spawns a new claude -p process for each message, which gives us
        structured JSON output instead of raw terminal text.
        """
        if self.status == SessionStatus.RUNNING:
            return  # Already processing

        self._set_status(SessionStatus.RUNNING)

        env = os.environ.copy()
        env["NO_COLOR"] = "1"

        try:
            proc = await asyncio.create_subprocess_exec(
                self.claude_binary,
                "-p", prompt,
                "--output-format", "stream-json",
                cwd=str(self.project_path),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )

            assert proc.stdout is not None
            full_text_parts: list[str] = []

            async for line_bytes in proc.stdout:
                line = line_bytes.decode("utf-8", errors="replace").strip()
                if not line:
                    continue

                event = parse_stream_event(line)
                if event:
                    self.events.append(event)

                    if event.event_type == EventType.COST:
                        self.cost = self.cost.add(
                            event.tokens_in, event.tokens_out, event.cost_usd
                        )

                    if event.event_type == EventType.TEXT:
                        full_text_parts.append(event.detail)

                    if self._on_event:
                        self._on_event(event)

            await proc.wait()
            self._set_status(SessionStatus.WAITING)

        except Exception as e:
            error_event = AgentEvent(
                event_type=EventType.ERROR,
                summary=f"❌ {str(e)[:100]}",
                detail=str(e),
            )
            self.events.append(error_event)
            if self._on_event:
                self._on_event(error_event)
            self._set_status(SessionStatus.ERROR)

    async def _read_output(self) -> None:
        """Read raw output from interactive session."""
        assert self._process is not None
        assert self._process.stdout is not None

        try:
            while True:
                chunk = await self._process.stdout.read(4096)
                if not chunk:
                    break
                text = chunk.decode("utf-8", errors="replace")
                if self._on_raw_output:
                    self._on_raw_output(text)
        except asyncio.CancelledError:
            pass
        finally:
            self._set_status(SessionStatus.STOPPED)

    async def send(self, message: str) -> None:
        """Send a message to the interactive session."""
        if self._process is None or self._process.stdin is None:
            # Fall back to structured mode
            await self.send_structured(message)
            return

        self._set_status(SessionStatus.RUNNING)
        self._process.stdin.write((message + "\n").encode("utf-8"))
        await self._process.stdin.drain()

    async def stop(self) -> None:
        """Stop the session gracefully."""
        if self._process is None:
            return

        if self._read_task:
            self._read_task.cancel()

        try:
            self._process.send_signal(signal.SIGTERM)
            await asyncio.wait_for(self._process.wait(), timeout=5.0)
        except (asyncio.TimeoutError, ProcessLookupError):
            try:
                self._process.kill()
            except ProcessLookupError:
                pass

        self._process = None
        self._set_status(SessionStatus.STOPPED)

    @property
    def is_alive(self) -> bool:
        return (
            self._process is not None and self._process.returncode is None
        ) or self.status in (SessionStatus.WAITING, SessionStatus.RUNNING)


class SessionManager:
    """Manages multiple Claude sessions across projects."""

    def __init__(self, claude_binary: str = "claude") -> None:
        self._sessions: dict[str, Session] = {}
        self._claude_binary = claude_binary

    def get_session(self, project_path: str) -> Session | None:
        return self._sessions.get(project_path)

    def get_or_create(self, project_path: str) -> Session:
        if project_path not in self._sessions:
            self._sessions[project_path] = Session(
                project_path=Path(project_path),
                claude_binary=self._claude_binary,
            )
        return self._sessions[project_path]

    async def start_session(self, project_path: str) -> Session:
        session = self.get_or_create(project_path)
        await session.start()
        return session

    async def stop_session(self, project_path: str) -> None:
        session = self._sessions.get(project_path)
        if session:
            await session.stop()

    async def stop_all(self) -> None:
        tasks = [s.stop() for s in self._sessions.values()]
        await asyncio.gather(*tasks, return_exceptions=True)

    @property
    def total_cost(self) -> float:
        return sum(s.cost.total_cost_usd for s in self._sessions.values())

    @property
    def active_count(self) -> int:
        return sum(1 for s in self._sessions.values() if s.is_alive)
