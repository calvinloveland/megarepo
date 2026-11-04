#!/usr/bin/env python3
"""Run the slop project checks on demand.

Usage:
    python scripts/check_slop.py

Python is not on PATH on this NixOS host; run it through a shell that has
python3 and pytest available, for example:

    nix-shell -p python3Packages.pytest --run "python scripts/check_slop.py"
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PROJECT = REPO_ROOT / "active" / "dev-tools" / "slop"


def run(cmd: list[str], cwd: Path, label: str, env: dict[str, str]) -> int:
    print(f"\n=== {label} ===")
    result = subprocess.run(cmd, cwd=cwd, env=env)
    if result.returncode != 0:
        print(f"FAILED: {label}")
    return result.returncode


def check() -> int:
    if not PROJECT.exists():
        print(f"Project directory not found: {PROJECT}")
        return 1

    env = dict(os.environ)
    inherited = env.get("PYTHONPATH")
    # Keep the interpreter's own PYTHONPATH (pytest lives there in nix-shell).
    env["PYTHONPATH"] = os.pathsep.join(
        part for part in (str(PROJECT / "src"), inherited) if part
    )
    exit_code = run([sys.executable, "-m", "pytest", "-q"], PROJECT, "slop unit tests", env)

    with tempfile.TemporaryDirectory() as tmp:
        workspace = Path(tmp)
        for example in sorted((PROJECT / "examples").glob("*.py")):
            shutil.copy2(example, workspace / example.name)
        names = [path.name for path in sorted(workspace.glob("*.py"))]
        store = str(workspace / ".slop" / "store")
        exit_code |= run(
            [sys.executable, "-m", "slop", "--store", store, "seal", *names],
            workspace,
            "seal examples",
            env,
        )
        exit_code |= run(
            [sys.executable, "-m", "slop", "--store", store, "check", ".", "--strict"],
            workspace,
            "check examples (strict)",
            env,
        )
        exit_code |= run(
            [sys.executable, "-m", "slop", "fmt", "--check", "."],
            workspace,
            "canonical form",
            env,
        )

    if exit_code == 0:
        print("\n✓ slop checks passed")
    else:
        print(f"\n✗ slop checks failed (exit {exit_code})")
    return exit_code


if __name__ == "__main__":
    sys.exit(check())
