"""Auto-discovery of projects - find git repos and Claude sessions automatically."""

from __future__ import annotations

import asyncio
import os
from dataclasses import dataclass
from pathlib import Path


# Common directories where developers keep projects
SCAN_DIRS = (
    "~/git",
    "~/projects",
    "~/code",
    "~/src",
    "~/repos",
    "~/dev",
    "~/workspace",
    "~/work",
    "~/Github",
    "~/Documents/Github",
)

# Directories to never descend into
SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", "venv", ".venv",
    "dist", "build", ".next", ".cache", "target", "vendor",
    ".tox", "env", ".cargo", "Pods",
}


@dataclass(frozen=True)
class DiscoveredProject:
    path: Path
    name: str
    has_claude_config: bool  # has .claude/ directory
    last_modified: float


async def discover_projects(
    extra_dirs: tuple[str, ...] = (),
    max_depth: int = 2,
) -> list[DiscoveredProject]:
    """Scan common directories for git repositories.

    Returns projects sorted by most recently modified first.
    """
    scan_paths = set()
    for d in (*SCAN_DIRS, *extra_dirs):
        expanded = Path(d).expanduser()
        if expanded.is_dir():
            scan_paths.add(expanded)

    # Also check CWD and its parent
    cwd = Path.cwd()
    scan_paths.add(cwd)
    if cwd.parent != cwd:
        scan_paths.add(cwd.parent)

    projects: dict[str, DiscoveredProject] = {}

    for base in scan_paths:
        _scan_dir(base, max_depth, 0, projects)

    # Sort by most recently modified
    result = sorted(projects.values(), key=lambda p: p.last_modified, reverse=True)
    return result


def _scan_dir(
    directory: Path,
    max_depth: int,
    current_depth: int,
    results: dict[str, DiscoveredProject],
) -> None:
    """Recursively scan for git repos up to max_depth."""
    if current_depth > max_depth:
        return

    try:
        entries = list(directory.iterdir())
    except (PermissionError, OSError):
        return

    # Check if this directory is a git repo
    git_dir = directory / ".git"
    if git_dir.exists():
        key = str(directory.resolve())
        if key not in results:
            claude_dir = directory / ".claude"
            try:
                mtime = git_dir.stat().st_mtime
            except OSError:
                mtime = 0.0

            results[key] = DiscoveredProject(
                path=directory.resolve(),
                name=directory.name,
                has_claude_config=claude_dir.is_dir(),
                last_modified=mtime,
            )
        return  # Don't descend into git repos

    # Recurse into subdirectories
    for entry in entries:
        if entry.is_dir() and entry.name not in SKIP_DIRS and not entry.name.startswith("."):
            _scan_dir(entry, max_depth, current_depth + 1, results)


async def find_active_claude_sessions() -> list[dict[str, str]]:
    """Find running Claude Code processes and their working directories."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "ps", "aux",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await proc.communicate()
        lines = stdout.decode("utf-8", errors="replace").splitlines()

        sessions = []
        for line in lines:
            if "claude" in line.lower() and "node" in line.lower():
                # Try to extract the working directory from /proc or lsof
                parts = line.split()
                if len(parts) > 1:
                    pid = parts[1]
                    sessions.append({"pid": pid, "command": " ".join(parts[10:])})

        return sessions
    except (FileNotFoundError, OSError):
        return []
