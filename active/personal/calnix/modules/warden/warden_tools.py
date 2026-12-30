"""Helpers for resolving host commands from minimal systemd service PATHs."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

FALLBACK_DIRS = (
    "/run/wrappers/bin",
    "/run/current-system/sw/bin",
    "/run/current-system/sw/sbin",
)


def resolve_command(name: str, extra_dirs: tuple[str, ...] = ()) -> str:
    """Resolve a command via PATH, then standard NixOS wrapper/system paths."""
    found = shutil.which(name)
    if found:
        return found
    for directory in (*extra_dirs, *FALLBACK_DIRS):
        candidate = Path(directory) / name
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return str(candidate)
    return name
