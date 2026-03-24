"""Parse Claude CLI stream-json output into structured UI events."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import Any


class EventType(Enum):
    THINKING = "thinking"
    TEXT = "text"
    TOOL_USE = "tool_use"
    TOOL_RESULT = "tool_result"
    ERROR = "error"
    SYSTEM = "system"
    COST = "cost"


@dataclass(frozen=True)
class AgentEvent:
    event_type: EventType
    summary: str  # Human-readable one-line summary
    detail: str = ""  # Full content if needed
    tool_name: str = ""
    file_path: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0


# Tool name → human-readable verb + icon
TOOL_LABELS = {
    "Read": ("📖 Reading", "file"),
    "Write": ("✏️ Writing", "file"),
    "Edit": ("✏️ Editing", "file"),
    "Bash": ("⚡ Running", "command"),
    "Glob": ("🔍 Searching files", "pattern"),
    "Grep": ("🔍 Searching content", "pattern"),
    "Agent": ("🤖 Spawning agent", "description"),
    "TodoWrite": ("📋 Updating tasks", ""),
    "WebFetch": ("🌐 Fetching URL", "url"),
    "WebSearch": ("🌐 Searching web", "query"),
}


def parse_stream_event(raw_line: str) -> AgentEvent | None:
    """Parse a single line of stream-json output into an AgentEvent."""
    line = raw_line.strip()
    if not line:
        return None

    try:
        data = json.loads(line)
    except json.JSONDecodeError:
        # Non-JSON line — treat as plain text
        return AgentEvent(
            event_type=EventType.TEXT,
            summary=line[:120],
            detail=line,
        )

    return _parse_json_event(data)


def _parse_json_event(data: dict[str, Any]) -> AgentEvent | None:
    """Parse a JSON event from Claude CLI stream output."""
    event_type = data.get("type", "")

    # Content block: assistant text
    if event_type == "content_block_delta":
        delta = data.get("delta", {})
        delta_type = delta.get("type", "")

        if delta_type == "text_delta":
            text = delta.get("text", "")
            return AgentEvent(
                event_type=EventType.TEXT,
                summary=text[:120],
                detail=text,
            )

        if delta_type == "thinking_delta":
            text = delta.get("thinking", "")
            return AgentEvent(
                event_type=EventType.THINKING,
                summary=f"💭 {text[:100]}",
                detail=text,
            )

    # Content block start: tool use begins
    if event_type == "content_block_start":
        block = data.get("content_block", {})
        if block.get("type") == "tool_use":
            tool_name = block.get("name", "unknown")
            return _make_tool_start_event(tool_name, {})

    # Tool use result (from the assistant message)
    if event_type == "result":
        result = data
        # Extract cost info if available
        usage = result.get("usage", {})
        tokens_in = usage.get("input_tokens", 0)
        tokens_out = usage.get("output_tokens", 0)

        # Rough cost estimate (Claude Sonnet pricing)
        cost = (tokens_in * 3.0 / 1_000_000) + (tokens_out * 15.0 / 1_000_000)

        if tokens_in or tokens_out:
            return AgentEvent(
                event_type=EventType.COST,
                summary=f"💰 {tokens_in + tokens_out:,} tokens · ${cost:.4f}",
                tokens_in=tokens_in,
                tokens_out=tokens_out,
                cost_usd=cost,
            )

    # Message start
    if event_type == "message_start":
        role = data.get("message", {}).get("role", "")
        if role == "assistant":
            return AgentEvent(
                event_type=EventType.SYSTEM,
                summary="🤖 Claude is responding...",
            )

    # Error
    if event_type == "error":
        error_msg = data.get("error", {}).get("message", str(data))
        return AgentEvent(
            event_type=EventType.ERROR,
            summary=f"❌ {error_msg[:100]}",
            detail=error_msg,
        )

    # System message from Claude CLI
    if event_type == "system":
        msg = data.get("message", "")
        return AgentEvent(
            event_type=EventType.SYSTEM,
            summary=msg[:120],
            detail=msg,
        )

    return None


def _make_tool_start_event(
    tool_name: str, params: dict[str, Any]
) -> AgentEvent:
    """Create a human-readable event for a tool invocation."""
    label_info = TOOL_LABELS.get(tool_name)

    if label_info:
        verb, param_key = label_info
        target = params.get(param_key, "") if param_key else ""
        if target:
            summary = f"{verb} {_truncate_path(str(target))}"
        else:
            summary = verb
    else:
        summary = f"🔧 {tool_name}"

    file_path = ""
    for key in ("file_path", "path", "file"):
        if key in params:
            file_path = str(params[key])
            break

    return AgentEvent(
        event_type=EventType.TOOL_USE,
        summary=summary,
        detail=json.dumps(params, ensure_ascii=False) if params else "",
        tool_name=tool_name,
        file_path=file_path,
    )


def _truncate_path(path: str, max_len: int = 50) -> str:
    """Truncate a file path intelligently, keeping the filename."""
    if len(path) <= max_len:
        return path
    parts = path.split("/")
    if len(parts) <= 2:
        return "…" + path[-(max_len - 1):]
    return "…/" + "/".join(parts[-2:])
