from __future__ import annotations

import json
import socket
import struct
import threading
import urllib.error
import urllib.request

import pytest

from calnix_bootstrap.discovery import parse_mdns_a_response, _encode_name
from calnix_bootstrap.models import Target, StateStore
from calnix_bootstrap.provisioner import ProvisionConfig, ProvisionError, load_auth_key, provision_target
from calnix_bootstrap.remote import CommandResult, SSHExecutor, parse_tailscale_status, probe_remote
from calnix_bootstrap.server import BootstrapServer, ServerConfig


class FakeExecutor:
    def __init__(self, *, has_nix=False, has_tailscale=False, joined=False, sudo=True, is_nixos=False):
        self.has_nix = has_nix
        self.has_tailscale = has_tailscale
        self.joined = joined
        self.sudo = sudo
        self.is_nixos = is_nixos
        self.tailscaled_active = has_tailscale and joined
        self.commands: list[str] = []
        self.auth_key_used = ""

    def _probe(self) -> str:
        nix_version = "nix (Nix) 2.24.0" if self.has_nix else ""
        ts_version = "1.80.0" if self.has_tailscale else ""
        lines = [
            "hostname=targetbox",
            "os_name=Debian GNU/Linux 12 (bookworm)",
            "kernel=6.1.0-amd64",
            "uid=1000",
            f"sudo_nopass={'yes' if self.sudo else 'no'}",
            f"has_nix={'yes' if self.has_nix else 'no'}",
            f"nix_version={nix_version}",
            f"has_tailscale={'yes' if self.has_tailscale else 'no'}",
            f"tailscale_version={ts_version}",
            "has_systemctl=yes",
            f"tailscaled_active={'yes' if self.tailscaled_active else 'no'}",
            "has_curl=yes",
            "has_wget=no",
            f"is_nixos={'yes' if self.is_nixos else 'no'}",
        ]
        return "\n".join(lines) + "\n"

    def run(self, command: str, *, stdin: str | None = None, timeout: int = 120) -> CommandResult:
        self.commands.append(command)
        if "printf 'hostname=%s" in command:
            return CommandResult(0, self._probe(), "")
        if "nixos.org/nix/install" in command:
            self.has_nix = True
            return CommandResult(0, "installed nix\n", "")
        if "nix --version" in command:
            return CommandResult(0, "nix (Nix) 2.24.0\n" if self.has_nix else "", "")
        if "tailscale.com/install.sh" in command:
            self.has_tailscale = True
            return CommandResult(0, "installed tailscale\n", "")
        if "systemctl is-active tailscaled" in command:
            return CommandResult(0 if self.tailscaled_active else 3, "", "")
        if "systemctl enable --now tailscaled" in command:
            self.tailscaled_active = True
            return CommandResult(0, "", "")
        if "tailscale up" in command:
            self.auth_key_used = (stdin or "").strip()
            self.joined = True
            self.tailscaled_active = True
            return CommandResult(0, "", "")
        if "tailscale status --json" in command:
            if not self.has_tailscale:
                return CommandResult(1, "", "not found")
            if self.joined:
                payload = {
                    "BackendState": "Running",
                    "Self": {"HostName": "targetbox", "TailscaleIPs": ["100.64.1.50"]},
                }
            else:
                payload = {"BackendState": "NeedsLogin", "Self": {"HostName": "targetbox", "TailscaleIPs": []}}
            return CommandResult(0, json.dumps(payload), "")
        return CommandResult(0, "", "")


def _target() -> Target:
    return Target(id="targetbox", name="targetbox", address="192.168.1.50", user="bootstrap")


def test_new_machine_bootstraps_and_rerun_is_noop():
    executor = FakeExecutor()
    target = _target()
    config = ProvisionConfig(auth_key="tskey-test-123")
    changed = provision_target(target, executor, config)
    assert changed is True
    assert target.state == "done"
    assert target.tailscale_ip == "100.64.1.50"
    assert [s.status for s in target.steps] == ["done", "done", "done"]
    assert executor.auth_key_used == "tskey-test-123"
    assert sum("nixos.org/nix/install" in c for c in executor.commands) == 1
    assert sum("tailscale.com/install.sh" in c for c in executor.commands) == 1
    assert sum("tailscale up" in c for c in executor.commands) == 1

    before = len(executor.commands)
    changed_again = provision_target(target, executor, config)
    assert changed_again is False
    assert target.state == "already_bootstrapped"
    assert [s.status for s in target.steps] == ["skipped", "skipped", "skipped"]
    second_commands = executor.commands[before:]
    assert all("install" not in c and "tailscale up" not in c for c in second_commands)
    assert len(second_commands) <= 2


def test_existing_machine_is_not_modified():
    executor = FakeExecutor(has_nix=True, has_tailscale=True, joined=True)
    target = _target()
    changed = provision_target(target, executor, ProvisionConfig(auth_key="tskey-test-123"))
    assert changed is False
    assert target.state == "already_bootstrapped"
    assert [s.status for s in target.steps] == ["skipped", "skipped", "skipped"]
    assert all("install" not in c and "tailscale up" not in c for c in executor.commands)


def test_missing_auth_key_reports_needs_input_then_resumes():
    executor = FakeExecutor()
    target = _target()
    changed = provision_target(target, executor, ProvisionConfig(auth_key=""))
    assert changed is True
    assert target.state == "needs_input"
    assert [s.status for s in target.steps] == ["done", "done", "needs_input"]
    assert not any("tailscale up" in c for c in executor.commands)

    before = len(executor.commands)
    changed = provision_target(target, executor, ProvisionConfig(auth_key="tskey-test-123"))
    assert changed is True
    assert target.state == "done"
    assert [s.status for s in target.steps] == ["skipped", "skipped", "done"]
    resumed = executor.commands[before:]
    assert not any("nixos.org/nix/install" in c or "tailscale.com/install.sh" in c for c in resumed)


def test_dry_run_never_mutates():
    executor = FakeExecutor()
    target = _target()
    changed = provision_target(target, executor, ProvisionConfig(auth_key="tskey", dry_run=True))
    assert changed is False
    assert target.state == "ready"
    assert not any("install" in c or "tailscale up" in c for c in executor.commands)


def test_ssh_failure_sets_error_state():
    class FailingExecutor:
        def run(self, command, *, stdin=None, timeout=120):
            return CommandResult(255, "", "ssh: connect to host 192.168.1.50 port 22: Connection refused")

    target = _target()
    with pytest.raises(ProvisionError) as excinfo:
        provision_target(target, FailingExecutor(), ProvisionConfig(auth_key="tskey"))
    assert target.state == "error"
    assert excinfo.value.step == "connect"


def test_tailscale_status_parser():
    state, ip, host = parse_tailscale_status(
        json.dumps({"BackendState": "Running", "Self": {"HostName": "newbox", "TailscaleIPs": ["100.1.2.3", "fd7a::1"]}})
    )
    assert (state, ip, host) == ("Running", "100.1.2.3", "newbox")
    assert parse_tailscale_status("not json") == ("unknown", "", "")


def test_ssh_executor_wraps_command_in_posix_sh():
    import subprocess

    executor = SSHExecutor("targetbox", user="calvin")
    remote_command = executor._argv("echo hi; echo 'x'")[-1]
    assert remote_command.startswith("sh -c ")
    completed = subprocess.run(["sh", "-c", remote_command], capture_output=True, text=True, check=False)
    assert completed.returncode == 0
    assert completed.stdout.splitlines() == ["hi", "x"]


def test_auth_key_file_and_env(tmp_path, monkeypatch):
    key_file = tmp_path / "key"
    key_file.write_text("# comment\ntskey-from-file\n")
    monkeypatch.delenv("CALNIX_TAILSCALE_AUTH_KEY", raising=False)
    assert load_auth_key(key_file) == "tskey-from-file"
    monkeypatch.setenv("CALNIX_TAILSCALE_AUTH_KEY", "tskey-from-env")
    assert load_auth_key(key_file) == "tskey-from-env"


def _mdns_response(name: str, ip: str, txid: int = 0x1234) -> bytes:
    header = struct.pack("!HHHHHH", txid, 0x8400, 1, 1, 0, 0)
    question = _encode_name(name) + struct.pack("!HH", 1, 1)
    answer = _encode_name(name) + struct.pack("!HHIH", 1, 1, 120, 4) + socket.inet_aton(ip)
    return header + question + answer


def test_mdns_response_parser():
    packet = _mdns_response("calnix-bootstrap.local", "192.168.1.77")
    assert parse_mdns_a_response(packet, "calnix-bootstrap.local") == ["192.168.1.77"]
    assert parse_mdns_a_response(packet, "other.local") == []


def test_state_store_round_trip(tmp_path):
    store_path = tmp_path / "state.json"
    store = StateStore(store_path)
    target, created = store.upsert_target(name="newbox", address="192.168.1.9")
    assert created is True
    target.state = "done"
    target.tailscale_ip = "100.1.2.3"
    store.save()

    reloaded = StateStore(store_path)
    loaded = reloaded.find("newbox")
    assert loaded is not None
    assert loaded.state == "done"
    assert loaded.tailscale_ip == "100.1.2.3"
    _, created_again = reloaded.upsert_target(name="newbox", address="192.168.1.9")
    assert created_again is False


def test_http_api(tmp_path):
    config = ServerConfig(
        host="127.0.0.1",
        port=0,
        state_file=tmp_path / "state.json",
        inventory_file=tmp_path / "inventory.json",
        netboot_dir=tmp_path / "netboot",
        auto_scan=False,
        auto_bootstrap=False,
        auth_key_file=str(tmp_path / "missing-key"),
    )
    server = BootstrapServer(config)
    httpd = server.create_http_server()
    port = httpd.server_address[1]
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(base + "/api/health", timeout=3) as response:
            assert json.loads(response.read())["ok"] is True

        request = urllib.request.Request(
            base + "/api/targets",
            data=json.dumps({"name": "newbox", "address": "192.168.1.9", "user": "bootstrap"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=3) as response:
            payload = json.loads(response.read())
            assert payload["created"] is True
            assert payload["target"]["state"] == "ready"

        with urllib.request.urlopen(base + "/api/status?device=cyd-test", timeout=3) as response:
            payload = json.loads(response.read())
            assert payload["summary"]["total"] == 1
            assert payload["targets"][0]["name"] == "newbox"
            assert payload["devices"][0]["id"] == "cyd-test"
            assert payload["auth_key_configured"] is False
            assert "local_time" in payload["system"]
            assert isinstance(payload["system"]["mem_used_pct"], int)
            assert "peers" in payload["system"]

        with urllib.request.urlopen(base + "/", timeout=3) as response:
            body = response.read().decode()
            assert "Calnix Bootstrap" in body

        netboot_dir = tmp_path / "netboot"
        netboot_dir.mkdir()
        (netboot_dir / "boot.ipxe").write_text("#!ipxe\necho hi\n")
        with urllib.request.urlopen(base + "/netboot/boot.ipxe", timeout=3) as response:
            assert response.read().decode().startswith("#!ipxe")
        try:
            urllib.request.urlopen(base + "/netboot/../state.json", timeout=3)
            raise AssertionError("path traversal should fail")
        except urllib.error.HTTPError as exc:
            assert exc.code == 404

        request = urllib.request.Request(base + "/api/targets/newbox", method="DELETE")
        with urllib.request.urlopen(request, timeout=3) as response:
            assert json.loads(response.read())["removed"] == "newbox"
    finally:
        httpd.shutdown()
        httpd.server_close()
        server.stop()
