#!/usr/bin/env python3
"""Full-screen console status screensaver for the dash NixOS host."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import socket
import subprocess
import time
from datetime import datetime
from pathlib import Path

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"
WHITE = "\033[37m"
BRIGHT_CYAN = "\033[96m"
BRIGHT_GREEN = "\033[92m"
BRIGHT_YELLOW = "\033[93m"
BRIGHT_RED = "\033[91m"
BRIGHT_BLUE = "\033[94m"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")

DIGITS = {
    "0": ["###", "# #", "# #", "# #", "###"],
    "1": [" # ", "## ", " # ", " # ", "###"],
    "2": ["###", "  #", "###", "#  ", "###"],
    "3": ["###", "  #", "###", "  #", "###"],
    "4": ["# #", "# #", "###", "  #", "  #"],
    "5": ["###", "#  ", "###", "  #", "###"],
    "6": ["###", "#  ", "###", "# #", "###"],
    "7": ["###", "  #", "  #", " # ", " # "],
    "8": ["###", "# #", "###", "# #", "###"],
    "9": ["###", "# #", "###", "  #", "###"],
    ":": ["   ", " # ", "   ", " # ", "   "],
    " ": ["  ", "  ", "  ", "  ", "  "],
}


def run(command: list[str], timeout: float = 4.0) -> str:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        return result.stdout if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def read(path: str) -> str:
    try:
        return Path(path).read_text()
    except OSError:
        return ""


def color(text: str, code: str) -> str:
    return f"{code}{text}{RESET}"


def plain_len(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def center(text: str, width: int) -> str:
    pad = max(0, (width - plain_len(text)) // 2)
    return " " * pad + text


def bar(pct: int, width: int = 28) -> str:
    pct = max(0, min(100, int(pct)))
    filled = int(width * pct / 100)
    color_code = BRIGHT_GREEN if pct < 70 else (BRIGHT_YELLOW if pct < 90 else BRIGHT_RED)
    bar_text = "#" * filled + "-" * (width - filled)
    return color(bar_text, color_code)


def format_uptime(seconds: float) -> str:
    seconds = int(seconds)
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes = rem // 60
    if days:
        return f"{days}d {hours}h {minutes}m"
    return f"{hours}h {minutes}m"


def big_text(text: str, scale: int = 2) -> list[str]:
    glyphs = [DIGITS.get(ch, DIGITS[" "]) for ch in text]
    rows = []
    for row in range(5):
        line = ""
        for glyph in glyphs:
            part = glyph[row]
            line += "".join(ch * scale for ch in part) + " " * scale
        rows.append(line.rstrip())
    # Double vertical resolution as well.
    return [line for row in rows for line in (row, row)]


def memory_pct() -> int:
    values: dict[str, int] = {}
    for line in read("/proc/meminfo").splitlines():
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


def disk_pct() -> int:
    try:
        stats = os.statvfs("/")
    except OSError:
        return 0
    if stats.f_blocks <= 0:
        return 0
    return int(round((stats.f_blocks - stats.f_bavail) * 100 / stats.f_blocks))


def load_avg() -> tuple[float, float, float]:
    try:
        one, five, fifteen = os.getloadavg()
        return one, five, fifteen
    except (OSError, AttributeError):
        return 0.0, 0.0, 0.0


def uptime_seconds() -> float:
    try:
        return float(read("/proc/uptime").split()[0])
    except (IndexError, ValueError):
        return 0.0


def temperatures() -> list[tuple[str, float]]:
    temps: list[tuple[str, float]] = []
    for zone in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):
        try:
            value = int((zone / "temp").read_text().strip()) / 1000.0
            name = (zone / "type").read_text().strip()
        except (OSError, ValueError):
            continue
        if -20 <= value <= 150:
            temps.append((name, value))
    return temps


def ip_addresses() -> dict[str, str]:
    addresses: dict[str, str] = {}
    raw = run(["ip", "-j", "-4", "addr", "show"])
    try:
        for item in json.loads(raw or "[]"):
            ifname = item.get("ifname", "")
            if ifname in ("lo", "docker0") or ifname.startswith("veth"):
                continue
            for info in item.get("addr_info", []):
                local = info.get("local")
                if local:
                    addresses[ifname] = local
                    break
    except json.JSONDecodeError:
        pass
    return addresses


def tailscale_info() -> dict:
    raw = run(["tailscale", "status", "--json"])
    try:
        data = json.loads(raw or "{}")
    except json.JSONDecodeError:
        data = {}
    self_info = data.get("Self") or {}
    peers = []
    for peer in (data.get("Peer") or {}).values():
        name = str(peer.get("HostName") or peer.get("DNSName") or "").split(".")[0]
        ips = peer.get("TailscaleIPs") or []
        peers.append(
            {
                "name": name or (ips[0] if ips else "?"),
                "ip": str(ips[0]) if ips else "",
                "online": bool(peer.get("Online")),
                "os": str(peer.get("OS") or ""),
            }
        )
    peers.sort(key=lambda p: (not p["online"], p["name"].lower()))
    ips = self_info.get("TailscaleIPs") or []
    return {
        "state": str(data.get("BackendState") or "Unknown"),
        "ip": str(ips[0]) if ips else "",
        "name": str(self_info.get("HostName") or socket.gethostname()),
        "peers": peers,
        "online": sum(1 for peer in peers if peer["online"]),
        "total": len(peers),
    }


def failed_units() -> list[str]:
    output = run(["systemctl", "--failed", "--no-legend", "--plain"])
    units: list[str] = []
    for line in output.splitlines():
        parts = line.split()
        if parts:
            units.append(parts[0].lstrip("●"))
    return units


def gather() -> dict:
    os_release = {}
    for line in read("/etc/os-release").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            os_release[key] = value.strip().strip('"')
    load1, load5, load15 = load_avg()
    return {
        "hostname": socket.gethostname(),
        "os": os_release.get("PRETTY_NAME", "NixOS"),
        "kernel": os.uname().release,
        "uptime": uptime_seconds(),
        "load": (load1, load5, load15),
        "cpus": os.cpu_count() or 1,
        "mem": memory_pct(),
        "disk": disk_pct(),
        "temps": temperatures(),
        "ips": ip_addresses(),
        "tailscale": tailscale_info(),
        "failed": failed_units(),
        "now": datetime.now(),
    }


def render(data: dict, page: int, width: int, height: int, page_count: int = 4) -> str:
    now: datetime = data["now"]
    ips: dict[str, str] = data["ips"]
    ts: dict = data["tailscale"]
    lines: list[str] = []

    header_left = color(" CALNIX // DASH ", f"{BOLD}{BLACK_ON_CYAN}")
    header_right = color(now.strftime("%a %b %d  %H:%M:%S"), f"{BOLD}{BRIGHT_CYAN}")
    inner_width = max(60, min(width, 100))
    left_margin = max(0, (width - inner_width) // 2)
    indent = " " * left_margin

    def add(text: str = "") -> None:
        lines.append(indent + text)

    # Header bar
    gap = max(1, inner_width - plain_len(header_left) - plain_len(header_right))
    add(header_left + " " * gap + header_right)
    add(color("=" * inner_width, CYAN))
    add()

    if page == 0:
        clock = now.strftime("%H:%M")
        for row in big_text(clock, scale=2):
            add(color(center(row, inner_width), f"{BOLD}{BRIGHT_CYAN}"))
        add()
        add(color(center(now.strftime("%A, %B %d, %Y"), inner_width), f"{BOLD}{WHITE}"))
        add()
        add(color(center(f"{data['hostname']}  -  {data['os']}", inner_width), BRIGHT_BLUE))
        add()
        lan_ips = [f"{ifname} {ip}" for ifname, ip in ips.items() if ifname != "tailscale0"]
        lan_text = "LAN: " + (", ".join(lan_ips) if lan_ips else "no address")
        add(color(center(lan_text, inner_width), WHITE))
        ts_text = f"Tailnet: {ts['name']} {ts['ip'] or 'offline'}  ({ts['online']}/{ts['total']} peers online)"
        add(color(center(ts_text, inner_width), BRIGHT_GREEN if ts["state"] == "Running" else YELLOW))
        add()
        add(color(center(f"uptime {format_uptime(data['uptime'])}   load {data['load'][0]:.2f}   {data['cpus']} cores", inner_width), DIM + WHITE))
    elif page == 1:
        add(color(center("SYSTEM RESOURCES", inner_width), f"{BOLD}{BRIGHT_CYAN}"))
        add()
        add(f"  {color('Host', BOLD)}      {data['hostname']}  ({data['os']})")
        add(f"  {color('Kernel', BOLD)}    {data['kernel']}")
        add(f"  {color('Uptime', BOLD)}    {format_uptime(data['uptime'])}")
        add()
        load_pct = int(min(100, data["load"][0] * 100 / max(1, data["cpus"])))
        add(f"  {color('Load', BOLD)}      [{bar(load_pct)}] {load_pct:3d}%   {data['load'][0]:.2f} {data['load'][1]:.2f} {data['load'][2]:.2f}")
        add(f"  {color('Memory', BOLD)}    [{bar(data['mem'])}] {data['mem']:3d}%")
        add(f"  {color('Disk /', BOLD)}    [{bar(data['disk'])}] {data['disk']:3d}%")
        add()
        if data["temps"]:
            temp_text = "  ".join(f"{name}: {value:.0f} C" for name, value in data["temps"][:4])
            add(f"  {color('Thermals', BOLD)}  {temp_text}")
        else:
            add(f"  {color('Thermals', BOLD)}  no sensors reported")
        lan_ips = [f"{ifname} {ip}" for ifname, ip in ips.items() if ifname != "tailscale0"]
        add(f"  {color('LAN', BOLD)}       {', '.join(lan_ips) if lan_ips else 'none'}")
        add(f"  {color('Tailscale', BOLD)} {ts['state']}  {ts['ip'] or 'no IP'}")
    elif page == 2:
        add(color(center("TAILNET PEERS", inner_width), f"{BOLD}{BRIGHT_CYAN}"))
        add()
        add(f"  {color('This node', BOLD)}  {ts['name']}  {ts['ip']}  [{ts['state']}]")
        add()
        if not ts["peers"]:
            add(color("  No peers reported", DIM))
        else:
            for peer in ts["peers"][:10]:
                if peer["online"]:
                    dot = color("*", BRIGHT_GREEN)
                    name = color(peer["name"], WHITE)
                    state = color("online ", BRIGHT_GREEN)
                else:
                    dot = color("o", DIM)
                    name = color(peer["name"], DIM)
                    state = color("offline", DIM)
                line = f"  {dot} {name:<26} {peer['ip']:<16} {state} {peer['os']}"
                add(line[:inner_width + 40])
        add()
        add(color(f"  {ts['online']} of {ts['total']} peers online", CYAN))
    else:
        add(color(center("CALNIX NODE STATUS", inner_width), f"{BOLD}{BRIGHT_CYAN}"))
        add()
        add(f"  {color('NixOS', BOLD)}      {data['os']}")
        add(f"  {color('Kernel', BOLD)}     {data['kernel']}")
        add(f"  {color('Repo', BOLD)}       /home/calvin/calnix")
        add()
        if data["failed"]:
            add(f"  {color('Failed units', BOLD)}  {color(str(len(data['failed'])), BRIGHT_RED)}")
            for unit in data["failed"][:5]:
                add(f"    {color('x', BRIGHT_RED)} {unit}")
        else:
            add(f"  {color('Failed units', BOLD)}  {color('none', BRIGHT_GREEN)}")
        add()
        add(f"  {color('Tailscale', BOLD)}  {ts['state']}  {ts['ip'] or 'offline'}")
        add(f"  {color('LAN', BOLD)}        {', '.join(ips.values()) or 'no address'}")
        add()
        add(color("  Ctrl+Alt+F2 for a text login console; SSH via Tailscale is enabled.", DIM + WHITE))

    # Pad to height and add footer.
    footer = color(f" status screensaver  |  page {page + 1}/{page_count}  |  {now.strftime('%H:%M:%S')} ", DIM + WHITE)
    body_height = max(1, height - 3)
    while len(lines) < body_height:
        lines.append("")
    lines = lines[:body_height]
    lines.append(indent + color("-" * inner_width, CYAN))
    lines.append(center(footer, width))

    # Redraw in place: home + each line cleared to end + clear below last line.
    out = ["\033[H"]
    for index, line in enumerate(lines):
        out.append(line)
        out.append("\033[K")
        if index < len(lines) - 1:
            out.append("\r\n")
    out.append("\033[J")
    return "".join(out)


BLACK_ON_CYAN = "\033[1;30;46m"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tty", default="/dev/tty1")
    parser.add_argument("--once", action="store_true", help="print one frame and exit")
    parser.add_argument("--seconds", type=float, default=0.0, help="run for N seconds (0 = forever)")
    args = parser.parse_args()

    data = gather()
    if args.once:
        print(render(data, 0, 100, 32))
        return 0

    fd = None
    started = time.time()
    last_gather = 0.0
    try:
        while args.seconds <= 0 or time.time() - started < args.seconds:
            now = time.time()
            if now - last_gather > 3.0:
                data = gather()
                last_gather = now
            data["now"] = datetime.now()
            if fd is None:
                try:
                    fd = os.open(args.tty, os.O_RDWR | os.O_NOCTTY)
                    os.write(fd, b"\033[?25l\033[2J")
                except OSError:
                    time.sleep(1)
                    continue
            try:
                cols, rows = os.get_terminal_size(fd)
            except OSError:
                cols, rows = shutil.get_terminal_size((100, 32))
            page = int(now / 12) % 4
            frame = render(data, page, cols, rows)
            try:
                os.write(fd, frame.encode("utf-8", "replace"))
            except OSError:
                try:
                    os.close(fd)
                except OSError:
                    pass
                fd = None
            time.sleep(1.0)
    finally:
        if fd is not None:
            try:
                os.write(fd, b"\033[?25h\033[0m")
                os.close(fd)
            except OSError:
                pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
