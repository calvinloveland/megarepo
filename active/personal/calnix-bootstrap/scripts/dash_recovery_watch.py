#!/usr/bin/env python3
"""Watch for the ASUS PN50 (dash) cold boot and finish its NixOS setup.

Phases:
1. Wait for the live netboot image with the NVMe visible again.
2. Verify the installed NixOS partitions/ESP exist.
3. Create the UEFI boot entry for systemd-boot and put it first in BootOrder.
4. Reboot into the installed dash system.
5. Sync the calnix repo to /home/calvin/calnix and join Tailscale using the
   controller's stored auth key.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import socket
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONTROLLER_DIR = PROJECT_ROOT / "controller"
if str(CONTROLLER_DIR) not in sys.path:
    sys.path.insert(0, str(CONTROLLER_DIR))

from calnix_bootstrap.discovery import resolve_mdns_name  # noqa: E402

HOME = Path.home()
CALNIX_REPO = PROJECT_ROOT.parent / "calnix"
STATE_DIR = HOME / ".local" / "state" / "calnix-bootstrap"
STATE_FILE = STATE_DIR / "dash-recovery.json"
AUTH_KEY_FILE = HOME / ".config" / "calnix-bootstrap" / "tailscale-auth-key"
SSH_KEY = HOME / ".ssh" / "id_ed25519"
TARGET_IPS = ["192.168.1.201", "192.168.1.203"]
DEFAULT_CALVIN_PASSWORD = "12345"


def log(message: str) -> None:
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}", flush=True)


class State:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict = {
            "phase": "waiting_live",
            "started_at": time.time(),
            "reboot_started_at": 0.0,
            "ip": "",
            "tailscale_ip": "",
            "message": "",
        }
        try:
            loaded = json.loads(path.read_text())
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except (OSError, json.JSONDecodeError):
            pass
        self.save()

    def update(self, **kwargs) -> None:
        self.data.update(kwargs)
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=2, sort_keys=True))
        os.replace(tmp, self.path)

    def __getitem__(self, key: str):
        return self.data.get(key)


def ssh_run(user: str, host: str, command: str, *, input_text: str | None = None, timeout: int = 30):
    args = [
        "ssh",
        "-o",
        "BatchMode=yes",
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        "-o",
        "ConnectTimeout=5",
        "-o",
        "ServerAliveInterval=5",
        "-i",
        str(SSH_KEY),
        f"{user}@{host}",
        "sh -c " + shlex.quote(command),
    ]
    try:
        return subprocess.run(
            args,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        class Result:
            returncode = 255
            stdout = ""
            stderr = str(exc)

        return Result()


def candidate_ips() -> list[str]:
    ips: list[str] = []
    for name in ("calnix-bootstrap.local", "dash.local", "dash.lan"):
        try:
            for ip in resolve_mdns_name(name) if name.endswith(".local") else [socket.gethostbyname(name)]:
                if ip not in ips and not ip.startswith("127."):
                    ips.append(ip)
        except OSError:
            pass
    for ip in TARGET_IPS:
        if ip not in ips:
            ips.append(ip)
    return ips


def probe_live(ip: str):
    result = ssh_run(
        "bootstrap",
        ip,
        "hostname; "
        "if [ -b /dev/nvme0n1 ]; then echo NVME_PRESENT; else echo NVME_MISSING; fi; "
        "lsblk -nr -o NAME,LABEL,FSTYPE 2>/dev/null; "
        "if command -v efibootmgr >/dev/null 2>&1; then echo EFIBOOTMGR_OK; else echo EFIBOOTMGR_MISSING; fi",
        timeout=12,
    )
    if result.returncode != 0:
        return None
    lines = result.stdout.splitlines()
    hostname = lines[0].strip() if lines else ""
    if hostname != "calnix-bootstrap":
        return None
    return {
        "ip": ip,
        "hostname": hostname,
        "nvme": "NVME_PRESENT" in lines,
        "efibootmgr": "EFIBOOTMGR_OK" in lines,
        "lsblk": lines,
    }


def probe_installed(ip: str):
    result = ssh_run("calvin", ip, "hostname", timeout=10)
    if result.returncode == 0 and result.stdout.strip() == "dash":
        return {"ip": ip, "hostname": "dash"}
    return None


def create_efi_entry(ip: str) -> str:
    """Create/reuse a systemd-boot UEFI entry and put it first in BootOrder."""
    list_result = ssh_run("bootstrap", ip, "sudo -n efibootmgr", timeout=20)
    if list_result.returncode != 0:
        raise RuntimeError(f"efibootmgr list failed: {list_result.stderr.strip()}")

    entries: dict[str, str] = {}
    order_line = ""
    for line in list_result.stdout.splitlines():
        if line.startswith("BootOrder:"):
            order_line = line.split(":", 1)[1].strip()
            continue
        match = re.match(r"^Boot([0-9A-Fa-f]{4})\*?\s+(.*)$", line)
        if match:
            entries[match.group(1).upper()] = match.group(2)

    entry_id = None
    for key, label in entries.items():
        if "NixOS dash" in label or "systemd-boot" in label.lower():
            entry_id = key
            break

    if entry_id is None:
        create_cmd = (
            "sudo -n efibootmgr -c -d /dev/nvme0n1 -p 1 "
            "-L 'NixOS dash' -l '\\\\EFI\\\\systemd\\\\systemd-bootx64.efi'"
        )
        create_result = ssh_run("bootstrap", ip, create_cmd, timeout=20)
        if create_result.returncode != 0:
            raise RuntimeError(
                "efibootmgr create failed: "
                + (create_result.stderr.strip() or create_result.stdout.strip())
            )
        log("created UEFI boot entry 'NixOS dash'")
        list_result = ssh_run("bootstrap", ip, "sudo -n efibootmgr", timeout=20)
        entries = {}
        for line in list_result.stdout.splitlines():
            match = re.match(r"^Boot([0-9A-Fa-f]{4})\*?\s+(.*)$", line)
            if match:
                entries[match.group(1).upper()] = match.group(2)
        for key, label in entries.items():
            if "NixOS dash" in label:
                entry_id = key
                break
    if entry_id is None:
        raise RuntimeError("could not find or create NixOS dash boot entry")

    old_order = [code.upper() for code in order_line.split(",") if code.strip()]
    new_order = [entry_id] + [code for code in old_order if code != entry_id]
    # Include any other entries not currently in BootOrder at the end.
    for code in entries:
        if code not in new_order:
            new_order.append(code)
    order_arg = ",".join(new_order)
    order_result = ssh_run("bootstrap", ip, f"sudo -n efibootmgr -o {shlex.quote(order_arg)}", timeout=20)
    if order_result.returncode != 0:
        raise RuntimeError(
            "efibootmgr set order failed: " + (order_result.stderr.strip() or order_result.stdout.strip())
        )
    verify = ssh_run("bootstrap", ip, "sudo -n efibootmgr", timeout=20)
    first = ""
    for line in verify.stdout.splitlines():
        if line.startswith("BootOrder:"):
            first = line.split(":", 1)[1].strip().split(",")[0].upper()
            break
    if first != entry_id:
        raise RuntimeError(f"BootOrder did not start with {entry_id}: {first}")
    log(f"set UEFI BootOrder to {order_arg} (disk entry {entry_id} first)")
    return entry_id


def verify_installed_partitions(ip: str) -> None:
    result = ssh_run(
        "bootstrap",
        ip,
        "sudo -n udevadm settle; "
        "test -b /dev/disk/by-label/nixos && echo ROOT_OK || echo ROOT_MISSING; "
        "test -b /dev/disk/by-label/BOOT && echo BOOT_OK || echo BOOT_MISSING",
        timeout=20,
    )
    if "ROOT_OK" not in result.stdout or "BOOT_OK" not in result.stdout:
        raise RuntimeError("installed nixos/BOOT filesystem labels are missing on NVMe")
    log("verified installed NixOS root (nixos) and ESP (BOOT) partitions on NVMe")


def reboot_live(ip: str) -> None:
    log("rebooting target into installed dash")
    ssh_run("bootstrap", ip, "sync; sudo -n reboot", timeout=10)


def tailscale_up(ip: str) -> str:
    key = ""
    try:
        for line in AUTH_KEY_FILE.read_text().splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                key = stripped
                break
    except OSError:
        key = ""
    if not key:
        raise RuntimeError("no Tailscale auth key configured on controller")

    status = ssh_run("calvin", ip, "tailscale status --json 2>/dev/null || true", timeout=15)
    try:
        payload = json.loads(status.stdout) if status.stdout.strip() else {}
    except json.JSONDecodeError:
        payload = {}
    if payload.get("BackendState") == "Running":
        ips = (payload.get("Self") or {}).get("TailscaleIPs") or []
        if ips:
            log(f"tailscale already running as {ips[0]}")
            return str(ips[0])

    log("bringing up Tailscale as dash")
    command = (
        "sudo -S -p '' tailscale up "
        f"--auth-key={shlex.quote(key)} --hostname=dash"
    )
    result = ssh_run(
        "calvin",
        ip,
        command,
        input_text=DEFAULT_CALVIN_PASSWORD + "\n",
        timeout=90,
    )
    if result.returncode != 0:
        stderr = (result.stderr or result.stdout).replace(key, "***").strip()
        raise RuntimeError(f"tailscale up failed: {stderr}")

    deadline = time.time() + 30
    last_state = "unknown"
    while time.time() < deadline:
        status = ssh_run("calvin", ip, "tailscale status --json 2>/dev/null || true", timeout=15)
        try:
            payload = json.loads(status.stdout) if status.stdout.strip() else {}
        except json.JSONDecodeError:
            payload = {}
        last_state = str(payload.get("BackendState") or "unknown")
        ip_list = (payload.get("Self") or {}).get("TailscaleIPs") or []
        if last_state == "Running" and ip_list:
            log(f"tailscale online as dash ({ip_list[0]})")
            return str(ip_list[0])
        time.sleep(2)
    raise RuntimeError(f"tailscale did not reach Running (state={last_state})")


def sync_repo(ip: str) -> None:
    if not CALNIX_REPO.is_dir():
        log(f"calnix repo not found at {CALNIX_REPO}; skipping repo sync")
        return
    mkdir = ssh_run("calvin", ip, "mkdir -p /home/calvin/calnix", timeout=15)
    if mkdir.returncode != 0:
        raise RuntimeError(f"could not create /home/calvin/calnix: {mkdir.stderr.strip()}")
    ssh_cmd = (
        f"ssh -o BatchMode=yes -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null "
        f"-i {shlex.quote(str(SSH_KEY))}"
    )
    result = subprocess.run(
        [
            "rsync",
            "-a",
            "--delete",
            "--exclude",
            "result",
            "--exclude",
            "__pycache__",
            "--exclude",
            ".pytest_cache",
            "--exclude",
            "pi-packages",
            "-e",
            ssh_cmd,
            str(CALNIX_REPO) + "/",
            f"calvin@{ip}:/home/calvin/calnix/",
        ],
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"repo sync failed: {(result.stderr or result.stdout).strip()}")
    log("synced calnix repo to /home/calvin/calnix on dash")


def finish_installed(ip: str, state: State) -> bool:
    if state["phase"] == "done":
        return True
    log(f"installed dash SSH is up at {ip}")
    state.update(phase="finishing", ip=ip)
    sync_repo(ip)
    tailscale_ip = tailscale_up(ip)
    state.update(phase="done", tailscale_ip=tailscale_ip, message="dash installed and online")
    log(f"DONE: dash is installed, SSH is up, Tailscale IP {tailscale_ip}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=float, default=7200.0, help="overall watch timeout in seconds")
    parser.add_argument("--interval", type=float, default=8.0)
    args = parser.parse_args()

    state = State(STATE_FILE)
    deadline = time.time() + args.timeout
    log(f"watchdog started phase={state['phase']} timeout={args.timeout:.0f}s")
    last_logged_live_missing_nvme = 0.0
    last_logged_wait = 0.0

    while time.time() < deadline:
        if state["phase"] == "done":
            return 0

        ips = candidate_ips()

        if state["phase"] in ("waiting_live", "waiting_nvme", "finishing"):
            # If the machine somehow booted straight into installed dash, finish it.
            finished_here = False
            for ip in ips:
                installed = probe_installed(ip)
                if installed:
                    try:
                        finish_installed(ip, state)
                        return 0
                    except Exception as exc:  # noqa: BLE001
                        log(f"finish step failed: {exc}")
                        time.sleep(args.interval)
                        finished_here = True
                        break
            if finished_here:
                continue

            live = None
            for ip in ips:
                live = probe_live(ip)
                if live:
                    break
            if not live:
                if time.time() - last_logged_wait > 60:
                    log("waiting for live netboot image / SSH on target...")
                    last_logged_wait = time.time()
                time.sleep(args.interval)
                continue

            ip = live["ip"]
            if not live["nvme"]:
                if time.time() - last_logged_live_missing_nvme > 60:
                    log(
                        f"live image at {ip} is up but NVMe is missing "
                        "(waiting for cold power cycle)"
                    )
                    last_logged_live_missing_nvme = time.time()
                state.update(phase="waiting_nvme", ip=ip)
                time.sleep(args.interval)
                continue

            log(f"live image at {ip} has NVMe present")
            try:
                verify_installed_partitions(ip)
                if not live["efibootmgr"]:
                    raise RuntimeError("efibootmgr is not installed in the live image")
                create_efi_entry(ip)
                state.update(phase="waiting_dash", ip=ip, reboot_started_at=time.time())
                reboot_live(ip)
                break
            except Exception as exc:  # noqa: BLE001
                log(f"live setup failed: {exc}")
                time.sleep(args.interval)
                continue

        if state["phase"] == "waiting_dash":
            rebooted_at = float(state["reboot_started_at"] or 0.0)
            if time.time() - rebooted_at > 300:
                log("timed out waiting for installed dash to SSH after reboot")
                state.update(phase="error", message="timeout waiting for installed dash")
                return 1
            for ip in ips:
                installed = probe_installed(ip)
                if installed:
                    try:
                        finish_installed(ip, state)
                        return 0
                    except Exception as exc:  # noqa: BLE001
                        log(f"post-boot finish failed: {exc}")
                        # Keep retrying finish until timeout, but don't reboot again.
                        state.update(phase="finishing", ip=ip)
                        break
            if state["phase"] == "waiting_dash" and time.time() - rebooted_at > 75:
                for ip in ips:
                    live = probe_live(ip)
                    if live:
                        log(
                            "target fell back to live netboot instead of booting dash; "
                            "stopping watchdog for manual inspection"
                        )
                        state.update(phase="error", message="disk boot fell back to PXE")
                        return 1
            time.sleep(args.interval)

    log("watchdog timed out")
    state.update(phase="error", message="watchdog timeout")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
