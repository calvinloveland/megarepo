from __future__ import annotations

import json
import os
import socket
import subprocess
import time
from pathlib import Path
from typing import Any


def _read_text(path: str | Path) -> str:
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def _memory_used_pct() -> int:
    values: dict[str, int] = {}
    for line in _read_text("/proc/meminfo").splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0].endswith(":"):
            try:
                values[parts[0][:-1]] = int(parts[1])
            except ValueError:
                pass
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", 0)
    if total <= 0:
        return 0
    return int(round((total - available) * 100 / total))


def _disk_used_pct(path: str = "/") -> int:
    try:
        stats = os.statvfs(path)
    except OSError:
        return 0
    total = stats.f_blocks
    available = stats.f_bavail
    if total <= 0:
        return 0
    return int(round((total - available) * 100 / total))


def _load1() -> float:
    try:
        return round(os.getloadavg()[0], 2)
    except (OSError, AttributeError):
        return 0.0


def _uptime_seconds() -> int:
    uptime = _read_text("/proc/uptime").split()
    try:
        return int(float(uptime[0]))
    except (IndexError, ValueError):
        return 0


def tailscale_peers() -> list[dict[str, Any]]:
    try:
        completed = subprocess.run(
            ["tailscale", "status", "--json"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if completed.returncode != 0 or not completed.stdout.strip():
        return []
    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return []
    peers: list[dict[str, Any]] = []
    for peer in (data.get("Peer") or {}).values():
        name = str(peer.get("HostName") or peer.get("DNSName") or "").split(".")[0]
        ips = peer.get("TailscaleIPs") or []
        allowed = peer.get("AllowedIPs") or []
        ip = str(ips[0]) if ips else (str(allowed[0]).split("/")[0] if allowed else "")
        peers.append(
            {
                "name": name or ip,
                "ip": ip,
                "os": str(peer.get("OS") or ""),
                "online": bool(peer.get("Online")),
                "last_seen": str(peer.get("LastSeen") or ""),
            }
        )
    peers.sort(key=lambda item: (not item["online"], item["name"].lower()))
    return peers[:12]


def collect_system_status() -> dict[str, Any]:
    peers = tailscale_peers()
    return {
        "hostname": socket.gethostname(),
        "uptime_s": _uptime_seconds(),
        "load1": _load1(),
        "cpus": os.cpu_count() or 1,
        "mem_used_pct": _memory_used_pct(),
        "disk_used_pct": _disk_used_pct("/"),
        "local_time": time.strftime("%H:%M"),
        "local_date": time.strftime("%a %b %d"),
        "peers": peers,
        "online_peers": sum(1 for peer in peers if peer["online"]),
        "total_peers": len(peers),
        "collected_at": time.time(),
    }
