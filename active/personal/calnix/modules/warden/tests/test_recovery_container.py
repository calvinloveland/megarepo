#!/usr/bin/env python3
"""Docker-isolated fault-injection tests for Warden recovery.

Run inside a disposable container as root:

    docker run --rm \
      -v "$PWD/modules/warden:/warden:ro" \
      -e WARDEN_CONTAINER_TEST=1 \
      -e PYTHONPATH=/warden \
      python:3.12-alpine \
      python -m unittest -v /warden/tests/test_recovery_container.py

The tests create fake ``sudo``/``systemctl``/``tailscale``/``nix``/``df``
commands and use a service-like PATH (without /run/wrappers/bin or
/run/current-system/sw/bin) to exercise the exact failure modes found on the
dash host: missing sudo on the service PATH, tailscale daemon down, 96% disk,
and failed systemd units.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

WARDEN_DIR = Path("/warden")
RUNNER = WARDEN_DIR / "runner.py"
REMEDIATION = WARDEN_DIR / "remediation.py"
CONTAINER_ONLY = os.environ.get("WARDEN_CONTAINER_TEST") == "1"

FAKE_SYSTEMCTL = r"""#!/bin/sh
STATE="$FAKE_STATE"
echo "systemctl $*" >> "$STATE/systemctl.log"
case "$1" in
  is-system-running)
    if [ -s "$STATE/failed_units" ]; then
      echo degraded
      exit 1
    fi
    echo running
    exit 0
    ;;
  list-units)
    if [ -s "$STATE/failed_units" ]; then
      while IFS= read -r unit; do
        [ -n "$unit" ] && echo "$unit loaded failed failed"
      done < "$STATE/failed_units"
    fi
    exit 0
    ;;
  restart)
    unit="$2"
    if [ "$unit" = "tailscaled" ]; then
      echo "100.64.0.9" > "$STATE/tailscale_ip"
    fi
    if [ -f "$STATE/failed_units" ]; then
      grep -vxF "$unit" "$STATE/failed_units" > "$STATE/failed_units.tmp" 2>/dev/null || true
      mv "$STATE/failed_units.tmp" "$STATE/failed_units"
    fi
    exit 0
    ;;
  start)
    if [ "$2" = "warden-rebuild" ]; then
      echo "rebuild-started" > "$STATE/rebuild_called"
    fi
    exit 0
    ;;
esac
exit 0
"""

FAKE_SUDO = r"""#!/bin/sh
if [ "$1" = "-S" ]; then
  shift
  if [ "$1" = "-p" ]; then
    shift 2
  fi
fi
exec "$@"
"""

FAKE_TAILSCALE = r"""#!/bin/sh
STATE="$FAKE_STATE"
echo "tailscale $*" >> "$STATE/tailscale.log"
if [ "$1" = "status" ]; then
  ip="$(cat "$STATE/tailscale_ip" 2>/dev/null || true)"
  if [ -n "$ip" ]; then
    printf '{"BackendState":"Running","Self":{"HostName":"testnode","TailscaleIPs":["%s"]}}\n' "$ip"
  else
    printf '{"BackendState":"NeedsLogin","Self":{"HostName":"testnode","TailscaleIPs":[]}}\n'
  fi
fi
exit 0
"""

FAKE_NIX = r"""#!/bin/sh
STATE="$FAKE_STATE"
echo "nix $*" >> "$STATE/nix.log"
if [ "$1" = "store" ] && [ "$2" = "gc" ]; then
  echo "deleting '/nix/store/dead-test-path'"
  echo "deleting '/nix/store/dead-test-path-2'"
fi
exit 0
"""

FAKE_DF = r"""#!/bin/sh
STATE="$FAKE_STATE"
printf 'Filesystem 1024-blocks Used Available Capacity Mounted on\n'
if [ -f "$STATE/disk_full" ]; then
  printf '/dev/test 1000000 960000 40000 96%% /\n'
else
  printf '/dev/test 1000000 100000 900000 10%% /\n'
fi
"""

FAKE_DU = r"""#!/bin/sh
printf '2G\t/var\n1G\t/nix\n'
"""

FAKE_PS = r"""#!/bin/sh
echo "1000 calvin 10.0 96.0 12345 6789 ? R 0:01 10:00 /usr/bin/bigproc --hog"
"""


def write_executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


@unittest.skipUnless(CONTAINER_ONLY, "run only inside the disposable recovery test container")
class WardenRecoveryContainerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.fakebin = Path("/tmp/warden-test-bin")
        cls.fakebin.mkdir(parents=True, exist_ok=True)
        write_executable(cls.fakebin / "systemctl", FAKE_SYSTEMCTL)
        write_executable(cls.fakebin / "df", FAKE_DF)
        write_executable(cls.fakebin / "du", FAKE_DU)
        write_executable(cls.fakebin / "ps", FAKE_PS)
        write_executable(Path("/run/wrappers/bin/sudo"), FAKE_SUDO)
        write_executable(Path("/run/current-system/sw/bin/tailscale"), FAKE_TAILSCALE)
        write_executable(Path("/run/current-system/sw/bin/nix"), FAKE_NIX)

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="warden-recovery-"))
        self.state = self.tmp / "state"
        self.state.mkdir()
        self.env = os.environ.copy()
        self.env.update(
            {
                "PATH": f"{self.fakebin}:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "FAKE_STATE": str(self.state),
                "WARDEN_STATE_DIR": str(self.state),
                "WARDEN_AUTO_REMEDIATE": "0",
                "PYTHONPATH": str(WARDEN_DIR),
            }
        )

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_check(self, name: str) -> tuple[int, dict]:
        proc = subprocess.run(
            [sys.executable, str(RUNNER), "--check", name, "--json"],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        return proc.returncode, json.loads(proc.stdout)

    def run_remediation(self) -> dict:
        proc = subprocess.run(
            [sys.executable, str(REMEDIATION), "--json", "run-all"],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def events(self) -> list[dict]:
        path = self.state / "events.log"
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]

    def test_systemd_failed_unit_is_restarted_and_check_services_are_ignored(self) -> None:
        (self.state / "failed_units").write_text(
            "warden-check-peer_health.service\ntest-broken.service\n"
        )
        code, result = self.run_check("systemd-health")
        self.assertEqual(code, 1)
        check = result["systemd-health"]
        self.assertEqual(check["status"], "fail")
        self.assertEqual([u["unit"] for u in check["data"]["failed_units"]], ["test-broken.service"])

        remediation = self.run_remediation()
        self.assertIn("systemd-health", remediation)
        self.assertEqual(remediation["systemd-health"]["status"], "success")
        self.assertIn("test-broken.service", remediation["systemd-health"]["message"])
        log = (self.state / "systemctl.log").read_text()
        self.assertIn("restart test-broken.service", log)
        self.assertNotIn("restart warden-check-peer_health.service", log)

        code, after = self.run_check("systemd-health")
        self.assertEqual(code, 0)
        # The intentionally failing warden-check unit still makes the overall
        # system state degraded (warn), but it is no longer listed as a failed
        # unit to remediate and the real broken unit is gone.
        self.assertIn(after["systemd-health"]["status"], ("pass", "warn"))
        self.assertEqual(after["systemd-health"]["data"]["failed_units"], [])
        self.assertTrue(any(e.get("type") == "remediation" for e in self.events()))

    def test_tailscale_outage_is_recovered(self) -> None:
        code, result = self.run_check("tailscale")
        self.assertEqual(code, 1)
        self.assertEqual(result["tailscale"]["status"], "fail")
        self.assertEqual(result["tailscale"]["data"]["backend_state"], "NeedsLogin")

        remediation = self.run_remediation()
        self.assertIn("tailscale", remediation)
        self.assertEqual(remediation["tailscale"]["status"], "success")
        self.assertIn("tailscaled", (self.state / "systemctl.log").read_text())
        self.assertEqual((self.state / "tailscale_ip").read_text().strip(), "100.64.0.9")

        code, after = self.run_check("tailscale")
        self.assertEqual(code, 0)
        self.assertEqual(after["tailscale"]["status"], "pass")
        self.assertEqual(after["tailscale"]["data"]["tailscale_ip"], "100.64.0.9")

    def test_disk_full_runs_nix_gc(self) -> None:
        (self.state / "disk_full").write_text("1")
        code, result = self.run_check("disk-usage")
        self.assertEqual(code, 1)
        self.assertEqual(result["disk-usage"]["status"], "fail")
        self.assertTrue(result["disk-usage"]["data"]["filesystems"][0]["used_pct"] >= 95)

        remediation = self.run_remediation()
        self.assertIn("disk-usage", remediation)
        self.assertEqual(remediation["disk-usage"]["status"], "success")
        self.assertIn("store gc", (self.state / "nix.log").read_text())
        self.assertIn("freed 2 paths", remediation["disk-usage"]["message"])

        (self.state / "disk_full").unlink()
        code, after = self.run_check("disk-usage")
        self.assertEqual(code, 0)
        self.assertEqual(after["disk-usage"]["status"], "pass")

    def test_high_memory_remediation_reports_offender(self) -> None:
        state = {
            "version": 1,
            "hostname": "testnode",
            "host_id": "test-id",
            "checks": {
                "memory": {
                    "check": "memory",
                    "status": "fail",
                    "message": "RAM at 97%",
                    "data": {"ram": {"used_pct": 97}, "thresholds": {"fail": 95}},
                }
            },
            "remediation_history": [],
        }
        (self.state / "state.json").write_text(json.dumps(state))
        remediation = self.run_remediation()
        self.assertIn("memory", remediation)
        self.assertEqual(remediation["memory"]["status"], "warning")
        self.assertIn("bigproc", remediation["memory"]["message"])

    def test_stale_system_config_triggers_warden_rebuild(self) -> None:
        state = {
            "version": 1,
            "hostname": "testnode",
            "host_id": "test-id",
            "checks": {
                "system-config": {
                    "check": "system-config",
                    "status": "fail",
                    "message": "config stale",
                    "data": {},
                }
            },
            "remediation_history": [],
        }
        (self.state / "state.json").write_text(json.dumps(state))
        remediation = self.run_remediation()
        self.assertIn("system-config", remediation)
        self.assertEqual(remediation["system-config"]["status"], "success")
        self.assertTrue((self.state / "rebuild_called").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
