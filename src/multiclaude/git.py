"""Git integration - read-only git status for projects."""

from __future__ import annotations

import asyncio
from pathlib import Path

from multiclaude.models.project import GitInfo


async def _run_git(cwd: Path, *args: str) -> str:
    """Run a git command and return stdout."""
    try:
        proc = await asyncio.create_subprocess_exec(
            "git",
            *args,
            cwd=str(cwd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=5.0)
        return stdout.decode("utf-8", errors="replace").strip()
    except (asyncio.TimeoutError, FileNotFoundError, OSError):
        return ""


async def get_git_info(project_path: Path) -> GitInfo:
    """Fetch git status for a project directory."""
    branch_out, status_out, log_out = await asyncio.gather(
        _run_git(project_path, "branch", "--show-current"),
        _run_git(project_path, "status", "--porcelain"),
        _run_git(project_path, "log", "--oneline", "-1"),
    )

    dirty_files = len([line for line in status_out.splitlines() if line.strip()])

    ahead = 0
    behind = 0
    rev_list = await _run_git(
        project_path, "rev-list", "--left-right", "--count", f"HEAD...@{{u}}"
    )
    if rev_list and "\t" in rev_list:
        parts = rev_list.split("\t")
        ahead = int(parts[0]) if parts[0].isdigit() else 0
        behind = int(parts[1]) if parts[1].isdigit() else 0

    return GitInfo(
        branch=branch_out or "(detached)",
        dirty_files=dirty_files,
        ahead=ahead,
        behind=behind,
        last_commit=log_out[:80] if log_out else "",
    )
