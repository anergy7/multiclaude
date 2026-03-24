"""Project and session state models."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class SessionStatus(Enum):
    IDLE = "idle"
    RUNNING = "running"
    WAITING = "waiting"
    ERROR = "error"
    STOPPED = "stopped"


@dataclass(frozen=True)
class GitInfo:
    branch: str = ""
    dirty_files: int = 0
    ahead: int = 0
    behind: int = 0
    last_commit: str = ""

    @property
    def status_icon(self) -> str:
        if self.dirty_files > 0:
            return "●"
        return "○"


@dataclass(frozen=True)
class Project:
    name: str
    path: Path
    session_status: SessionStatus = SessionStatus.IDLE
    git_info: GitInfo = field(default_factory=GitInfo)
    last_message: str = ""
    token_usage: int = 0

    def with_status(self, status: SessionStatus) -> Project:
        return Project(
            name=self.name,
            path=self.path,
            session_status=status,
            git_info=self.git_info,
            last_message=self.last_message,
            token_usage=self.token_usage,
        )

    def with_git_info(self, git_info: GitInfo) -> Project:
        return Project(
            name=self.name,
            path=self.path,
            session_status=self.session_status,
            git_info=git_info,
            last_message=self.last_message,
            token_usage=self.token_usage,
        )

    def with_last_message(self, message: str) -> Project:
        return Project(
            name=self.name,
            path=self.path,
            session_status=self.session_status,
            git_info=self.git_info,
            last_message=message,
            token_usage=self.token_usage,
        )
