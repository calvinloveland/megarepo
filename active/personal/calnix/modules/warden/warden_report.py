#!/usr/bin/env python3
"""
Warden status reporter.

Builds a compact health summary from local Warden state and POSTs it to every
configured peer's `/warden/alert` endpoint.  Each receiving Warden stores the
report in its peer-status cache, so every host can show the health of the
whole mesh without polling or reading another host's filesystem.

The script is intentionally stdlib-only and runs as a short-lived oneshot
service (`warden-report.service`) under the systemd timer.
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

from warden_state import get_hostname, load_state, utc_now

STATE_DIR = os.environ.get("WARDEN_STATE_DIR", "/var/lib/warden")
CONFIG_PATHS = [
    "/etc/warden/config.json",
    os.path.join(STATE_DIR, "config.json"),
]


def load_config() -> dict[str, Any]:
    for path in CONFIG_PATHS:
        try:
            with open(path) as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            continue
    return {}


def build_report() -> dict[str, Any]:
    state = load_state()
    checks = state.get("checks", {})
    check_states = {
        name: check.get("status", "unknown") for name, check in checks.items()
    }
    failed = sorted(n for n, s in check_states.items() if s in ("fail", "critical"))
    warnings = sorted(n for n, s in check_states.items() if s == "warn")
    passed = sum(1 for s in check_states.values() if s == "pass")

    status = "healthy" if not failed else "degraded"
    summary = (
        f"{status}: {passed}/{len(check_states)} pass"
        + (f", {len(warnings)} warn" if warnings else "")
        + (f", {len(failed)} fail" if failed else "")
    )

    return {
        "hostname": get_hostname(),
        "status": status,
        "summary": summary,
        "timestamp": utc_now(),
        "check_count": len(check_states),
        "failed_checks": failed,
        "warning_checks": warnings,
        "data": {
            "checks": check_states,
            "failed_checks": failed,
            "warning_checks": warnings,
            "source": "warden-report",
        },
    }


def post_to_peer(peer_name: str, peer_cfg: dict[str, Any], report: dict[str, Any]) -> tuple[str, bool, str]:
    host = peer_cfg.get("host", peer_name)
    port = int(peer_cfg.get("port", 9090))
    url = f"http://{host}:{port}/warden/alert"
    body = json.dumps(report).encode()
    req = urllib.request.Request(
        url,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Warden-Host": report["hostname"],
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=3) as resp:
            if 200 <= resp.status < 300:
                return peer_name, True, f"sent ({resp.status})"
            return peer_name, False, f"HTTP {resp.status}"
    except Exception as exc:  # noqa: BLE001 - report every failure
        return peer_name, False, str(exc)


def main() -> int:
    report = build_report()
    peers = {
        name: cfg
        for name, cfg in (load_config().get("peers") or {}).items()
        if cfg.get("enabled", True)
    }
    if not peers:
        print(json.dumps({"host": report["hostname"], "peers": {}, "sent": 0}))
        return 0

    results: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=min(8, len(peers))) as pool:
        futures = {
            pool.submit(post_to_peer, name, cfg, report): name
            for name, cfg in peers.items()
        }
        for future in as_completed(futures):
            name, ok, detail = future.result()
            results[name] = {"ok": ok, "detail": detail}

    sent = sum(1 for r in results.values() if r["ok"])
    print(json.dumps({
        "host": report["hostname"],
        "status": report["status"],
        "summary": report["summary"],
        "sent": sent,
        "total": len(peers),
        "peers": results,
    }, sort_keys=True))
    # Peers being offline is normal; this reporter itself succeeded.
    return 0


if __name__ == "__main__":
    sys.exit(main())
