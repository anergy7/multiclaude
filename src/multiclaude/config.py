"""Configuration management for MultiClaude."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_DIR = Path.home() / ".config" / "multiclaude"
CONFIG_FILE = CONFIG_DIR / "config.json"


@dataclass(frozen=True)
class AppConfig:
    projects: tuple[str, ...] = ()
    claude_binary: str = "claude"
    theme: str = "dark"
    max_sessions: int = 8

    @staticmethod
    def load() -> AppConfig:
        if CONFIG_FILE.exists():
            data = json.loads(CONFIG_FILE.read_text())
            return AppConfig(
                projects=tuple(data.get("projects", [])),
                claude_binary=data.get("claude_binary", "claude"),
                theme=data.get("theme", "dark"),
                max_sessions=data.get("max_sessions", 8),
            )
        return AppConfig()

    def save(self) -> None:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        data = {
            "projects": list(self.projects),
            "claude_binary": self.claude_binary,
            "theme": self.theme,
            "max_sessions": self.max_sessions,
        }
        CONFIG_FILE.write_text(json.dumps(data, indent=2))

    def add_project(self, path: str) -> AppConfig:
        if path in self.projects:
            return self
        return AppConfig(
            projects=(*self.projects, path),
            claude_binary=self.claude_binary,
            theme=self.theme,
            max_sessions=self.max_sessions,
        )

    def remove_project(self, path: str) -> AppConfig:
        return AppConfig(
            projects=tuple(p for p in self.projects if p != path),
            claude_binary=self.claude_binary,
            theme=self.theme,
            max_sessions=self.max_sessions,
        )
