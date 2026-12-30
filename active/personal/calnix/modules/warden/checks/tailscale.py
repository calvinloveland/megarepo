#!/usr/bin/env python3
"""
Warden check: tailscale

Reports whether the Tailscale daemon is connected and has at least one
Tailscale IP. Used by auto-remediation to bring a host back onto the tailnet
when its networking daemon has stopped or lost its session.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

CHECK_NAME = "tailscale"

WARDEN_DIR = Path(__file__).resolve().parent.parent
if str(WARDEN_DIR) not in sys.path:
    sys.path.insert(0, str(WARDEN_DIR))

from warden_tools import resolve_command  # noqa: E402


def get_config() -> dict[str, Any]:
    config_str = os.environ.get("WARDEN_CHECK_CONFIG", "{}")
    try:
        return json.loads(config_str)
    except json.JSONDecodeError:
        return {}


def check_tailscale(config: dict[str, Any]) -> dict[str, Any]:
    tailscale = resolve_command("tailscale")
    try:
        result = subprocess.run(
            [tailscale, "status", "--json"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as exc:
        return {
            "check": CHECK_NAME,
            "status": "fail",
            "message": f"tailscale status failed: {exc}",
            "data": {"backend_state": "Unavailable", "tailscale_ip": ""},
        }

    if result.returncode != 0:
        return {
            "check": CHECK_NAME,
            "status": "fail",
            "message": (result.stderr.strip() or result.stdout.strip() or "tailscale status failed")[:200],
            "data": {"backend_state": "Unavailable", "tailscale_ip": ""},
        }

    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        return {
            "check": CHECK_NAME,
            "status": "fail",
            "message": f"invalid tailscale status JSON: {exc}",
            "data": {"backend_state": "Unknown", "tailscale_ip": ""},
        }

    state = str(payload.get("BackendState") or "Unknown")
    self_info = payload.get("Self") or {}
    ips = self_info.get("TailscaleIPs") or []
    ip = str(ips[0]) if ips else ""
    hostname = str(self_info.get("HostName") or self_info.get("DNSName") or "")
    data = {
        "backend_state": state,
        "tailscale_ip": ip,
        "hostname": hostname,
        "online": bool(self_info.get("Online", state == "Running")),
    }

    if state == "Running" and ip:
        return {
            "check": CHECK_NAME,
            "status": "pass",
            "message": f"Tailscale connected as {hostname or 'this host'} ({ip})",
            "data": data,
        }
    return {
        "check": CHECK_NAME,
        "status": "fail",
        "message": f"Tailscale not connected (state={state})",
        "data": data,
    }


def main():
    result = check_tailscale(get_config())
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["status"] in ("pass", "warn") else 1)


if __name__ == "__main__":
    main()
