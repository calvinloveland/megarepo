#!/usr/bin/env python3
"""
wardend — Warden HTTP API daemon for inter-warden communication.

Listens on the Tailscale interface (or configurable address) and serves
health status, check results, and peer management endpoints.

Usage:
  wardend [--port 9090] [--bind 0.0.0.0]
  wardend --help

Designed to run as a systemd service managed by the Warden Nix module.
"""

from __future__ import annotations

import argparse
import http.server
import json
import os
import socket
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path
from typing import Any

WARDEN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(WARDEN_DIR))

from warden_state import (
    append_event,
    get_hostname,
    get_or_create_host_id,
    load_config,
    load_peer_status,
    load_state,
    list_peers,
    read_events,
    save_peer_status,
    utc_now,
)


# ── API handlers ────────────────────────────────────────────────────


class WardenHTTPHandler(http.server.BaseHTTPRequestHandler):
    """HTTP request handler for the Warden API."""

    # Shared state set by the server
    warden_config: dict[str, Any] = {}
    server_start_time: str = ""

    def log_message(self, format: str, *args: Any) -> None:
        """Log to stderr with timestamp."""
        sys.stderr.write(f"[wardend] {time.strftime('%Y-%m-%dT%H:%M:%S')} {args[0]} {args[1]} {args[2]}\n")

    def _send_json(self, data: dict[str, Any], status: int = 200) -> None:
        """Send a JSON response."""
        body = json.dumps(data, indent=2, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Warden-Host", get_hostname())
        self.send_header("X-Warden-Version", "1")
        self.end_headers()
        self.wfile.write(body)

    def _read_body(self) -> dict[str, Any]:
        """Read and parse JSON request body."""
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        try:
            body = self.rfile.read(content_length)
            return json.loads(body)
        except (json.JSONDecodeError, OSError):
            return {}

    # ── Routes ──────────────────────────────────────────────────

    def do_GET(self) -> None:
        path = self.path.rstrip("/")

        if path == "/warden/status" or path == "/":
            return self._handle_status()
        elif path == "/warden/checks":
            return self._handle_checks()
        elif path.startswith("/warden/check/"):
            check_name = path[len("/warden/check/"):]
            return self._handle_check(check_name)
        elif path == "/warden/peers":
            return self._handle_peers()
        elif path == "/warden/storage":
            return self._handle_storage()
        elif path == "/warden/access":
            return self._handle_access()
        elif path == "/warden/events":
            return self._handle_events()
        elif path == "/warden/messages":
            return self._handle_messages()
        elif path == "/warden/health":
            return self._send_json({"status": "ok", "uptime_seconds": self._uptime()})
        else:
            self._send_json({"error": "Not found", "path": path}, 404)

    def do_POST(self) -> None:
        path = self.path.rstrip("/")

        if path.startswith("/warden/remediate/"):
            check_name = path[len("/warden/remediate/"):]
            return self._handle_remediate(check_name)
        elif path == "/warden/message":
            return self._handle_message()
        elif path == "/warden/alert":
            return self._handle_alert()
        elif path.startswith("/warden/backup/"):
            action = path[len("/warden/backup/"):]
            return self._handle_backup(action)
        else:
            self._send_json({"error": "Not found", "path": path}, 404)

    # ── Handlers ────────────────────────────────────────────────

    def _uptime(self) -> float:
        return time.time() - self.server_start_time_epoch

    def _handle_status(self) -> None:
        state = load_state()
        state["_peer"] = {
            "api_version": 1,
            "hostname": get_hostname(),
            "host_id": get_or_create_host_id(),
            "uptime_seconds": self._uptime(),
        }
        # Add a concise summary for peer consumption
        checks = state.get("checks", {})
        state["summary"] = {
            "check_count": len(checks),
            "pass_count": sum(1 for c in checks.values() if c.get("status") == "pass"),
            "warn_count": sum(1 for c in checks.values() if c.get("status") == "warn"),
            "fail_count": sum(1 for c in checks.values() if c.get("status") == "fail"),
            "overall": "healthy" if all(c.get("status") in ("pass", "warn") for c in checks.values()) else "degraded",
        }
        # Expose configured peers so clients can distinguish "down" from
        # "never reported" without reading root-owned config files.
        configured: dict[str, Any] = {}
        for cfg_path in ("/etc/warden/config.json", os.path.join(os.environ.get("WARDEN_STATE_DIR", "/var/lib/warden"), "config.json")):
            try:
                with open(cfg_path) as f:
                    configured = json.load(f).get("peers") or {}
                break
            except (OSError, json.JSONDecodeError):
                continue
        state["_configured_peers"] = sorted(
            name for name, cfg in configured.items()
            if isinstance(cfg, dict) and cfg.get("enabled", True)
        )
        self._send_json(state)

    def _handle_checks(self) -> None:
        state = load_state()
        checks = state.get("checks", {})
        self._send_json({"checks": checks, "count": len(checks)})

    def _handle_check(self, check_name: str) -> None:
        state = load_state()
        checks = state.get("checks", {})
        if check_name in checks:
            self._send_json({"check": check_name, "result": checks[check_name]})
        else:
            self._send_json({"error": f"Check not found: {check_name}", "available": list(checks.keys())}, 404)

    def _handle_peers(self) -> None:
        peer_list = list_peers()
        peers_detail: dict[str, Any] = {}
        for name in peer_list:
            status = load_peer_status(name)
            peers_detail[name] = status or {"status": "unknown", "last_seen": None}
        self._send_json({"peers": peers_detail, "count": len(peer_list)})

    def _handle_storage(self) -> None:
        """Return the HomeCluster storage report for this node."""
        try:
            from warden_state import get_storage_report
            report = get_storage_report()
            if report:
                self._send_json({"storage": report})
            else:
                self._send_json({"storage": {}, "message": "HomeCluster not available"})
        except Exception as e:
            self._send_json({"error": str(e)}, 500)

    def _handle_access(self) -> None:
        """Return access tracking data from ClusterMetadata."""
        try:
            from homecluster.metadata import ClusterMetadata
            config = load_config()
            hc = config.get("homecluster", {})
            db = hc.get("metadataDb", "/var/lib/homecluster/metadata.db")
            meta = ClusterMetadata(db)
            placements = meta.list_placements()
            access_data = [
                {
                    "path": p["logical_path"],
                    "reads": p.get("read_count", 0),
                    "writes": p.get("write_count", 0),
                    "temperature": p.get("temperature", "cold"),
                    "last_access": p.get("last_access", ""),
                }
                for p in placements
            ]
            self._send_json({"access": access_data, "count": len(access_data)})
        except ImportError:
            self._send_json({"access": [], "message": "HomeCluster not available"})
        except Exception as e:
            self._send_json({"error": str(e)}, 500)

    def _handle_events(self) -> None:
        try:
            n = int(self.path.split("?n=")[1]) if "?n=" in self.path else 50
        except (IndexError, ValueError):
            n = 50
        events = read_events(tail=min(n, 500))
        self._send_json({"events": events, "count": len(events)})

    def _handle_message(self) -> None:
        body = self._read_body()
        sender = self.headers.get("X-Warden-Host", body.get("from", "unknown"))
        kind = str(body.get("kind", "message"))
        text = str(body.get("text", ""))
        if not text.strip():
            self._send_json({"error": "message text required"}, 400)
            return
        message = {
            "type": "message",
            "from": sender,
            "kind": kind,
            "text": text,
            "timestamp": utc_now(),
        }
        append_event(message)
        self._send_json({"status": "accepted", "message": message})

    def _handle_messages(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        try:
            limit = max(1, min(int(params.get("limit", ["20"])[0]), 200))
        except (TypeError, ValueError):
            limit = 20
        kind = params.get("kind", [None])[0]
        events = read_events(tail=500, event_type="message")
        if kind:
            events = [e for e in events if e.get("kind") == kind]
        events = events[-limit:]
        self._send_json({"messages": events, "count": len(events)})

    def _handle_remediate(self, check_name: str) -> None:
        body = self._read_body()
        state = load_state()
        # Record remediation request
        entry = {
            "check": check_name,
            "action": body.get("action", "requested"),
            "status": "pending",
            "timestamp": utc_now(),
            "triggered_by": f"peer:{self.headers.get('X-Warden-Host', 'unknown')}",
            "peer_payload": body,
        }
        remediation_history = state.get("remediation_history", [])
        remediation_history.append(entry)
        state["remediation_history"] = remediation_history
        from warden_state import save_state as ss
        ss(state)
        append_event({"type": "remediation", **entry})
        self._send_json({"status": "accepted", "entry": entry})

    def _handle_alert(self) -> None:
        body = self._read_body()
        # Cache the peer's status
        peer_host = self.headers.get("X-Warden-Host", body.get("hostname", "unknown"))
        previous = load_peer_status(peer_host) or {}
        changed = (
            previous.get("status") != body.get("status", "unknown")
            or previous.get("summary") != body.get("summary", "")
        )
        save_peer_status(peer_host, {
            "status": body.get("status", "unknown"),
            "summary": body.get("summary", ""),
            "timestamp": utc_now(),
            "source": "alert",
            "data": body,
        })
        if changed:
            append_event({
                "type": "peer",
                "peer": peer_host,
                "event": "alert_received",
                "payload": body,
            })
        self._send_json({"status": "acknowledged", "peer": peer_host})

    def _handle_backup(self, action: str) -> None:
        self._send_json({
            "status": "not_implemented",
            "action": action,
            "message": "Backup pull API coming in Phase 4",
        })

    # Silence noisy HTTP server logs
    def log_request(self, code: Any = "-", size: Any = "-") -> None:
        if code != 200:
            super().log_request(code, size)


def find_tailscale_ip() -> str | None:
    """Get the first Tailscale IP address for binding."""
    try:
        # Try with sudo first (warden user needs sudo to access tailscale socket)
        # Use absolute path — the service PATH doesn't include /run/wrappers/bin
        import shutil
        sudo_path = shutil.which("sudo") or "/run/wrappers/bin/sudo"
        for cmd in [
            [sudo_path, "tailscale", "status", "--json"],
            ["tailscale", "status", "--json"],
        ]:
            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=10,
                )
                if result.returncode == 0:
                    data = json.loads(result.stdout)
                    self_info = data.get("Self", {})
                    ips = self_info.get("TailscaleIPs", [])
                    if ips:
                        return ips[0]
            except Exception:
                continue
    except Exception:
        pass
    return None


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Warden HTTP API daemon")
    parser.add_argument("--port", type=int, default=9090, help="Port to listen on")
    parser.add_argument("--bind", default=None, help="Address to bind (default: 0.0.0.0)")
    parser.add_argument("--state-dir", default=None, help="Warden state directory")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Set state dir
    if args.state_dir:
        os.environ["WARDEN_STATE_DIR"] = args.state_dir

    # Bind all interfaces by default.  The old Tailscale-IP-only startup
    # decision raced tailscaled at boot and permanently bound to 127.0.0.1
    # when Tailscale was not yet up, making peer reporting unreachable.
    bind = args.bind or os.environ.get("WARDEN_BIND", "0.0.0.0")

    # Start server
    server_addr = (bind, args.port)
    WardenHTTPHandler.warden_config = load_config()
    WardenHTTPHandler.server_start_time = utc_now()
    WardenHTTPHandler.server_start_time_epoch = time.time()

    server = http.server.HTTPServer(server_addr, WardenHTTPHandler)
    server.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

    print(f"[wardend] Listening on {bind}:{args.port}", file=sys.stderr)
    print(f"[wardend] Hostname: {get_hostname()}", file=sys.stderr)
    print(f"[wardend] Host ID:  {get_or_create_host_id()}", file=sys.stderr)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[wardend] Shutting down", file=sys.stderr)
        server.shutdown()


if __name__ == "__main__":
    main()
