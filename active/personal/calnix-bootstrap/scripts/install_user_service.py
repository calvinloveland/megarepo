#!/usr/bin/env python3
"""Install and start the calnix-bootstrapd systemd user service."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = PROJECT_ROOT / "deploy" / "calnix-bootstrapd.service"
UNIT_NAME = "calnix-bootstrapd.service"


def _python_path() -> str:
    system_python = Path("/run/current-system/sw/bin/python3")
    if system_python.exists():
        return str(system_python)
    return sys.executable


def render_unit() -> str:
    template = TEMPLATE.read_text()
    return template.replace("@REPO_ROOT@", str(PROJECT_ROOT)).replace("@PYTHON@", _python_path())


def install() -> Path:
    unit_dir = Path.home() / ".config" / "systemd" / "user"
    unit_dir.mkdir(parents=True, exist_ok=True)
    unit_path = unit_dir / UNIT_NAME
    unit_path.write_text(render_unit())
    config_dir = Path.home() / ".config" / "calnix-bootstrap"
    config_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    state_dir = Path.home() / ".local" / "state" / "calnix-bootstrap"
    state_dir.mkdir(parents=True, exist_ok=True)
    return unit_path


def systemctl(*args: str) -> None:
    subprocess.run(["systemctl", "--user", *args], check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--no-start", action="store_true", help="write the unit but do not enable/start it")
    parser.add_argument("--uninstall", action="store_true", help="disable, stop, and remove the unit")
    args = parser.parse_args()

    unit_path = Path.home() / ".config" / "systemd" / "user" / UNIT_NAME
    if args.uninstall:
        subprocess.run(["systemctl", "--user", "disable", "--now", UNIT_NAME], check=False)
        if unit_path.exists():
            unit_path.unlink()
        systemctl("daemon-reload")
        print(f"removed {unit_path}")
        return 0

    unit_path = install()
    print(f"wrote {unit_path}")
    systemctl("daemon-reload")
    if not args.no_start:
        systemctl("enable", "--now", UNIT_NAME)
        print(f"started {UNIT_NAME}")
        subprocess.run(["systemctl", "--user", "--no-pager", "status", UNIT_NAME], check=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
