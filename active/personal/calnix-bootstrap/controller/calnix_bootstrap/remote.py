from __future__ import annotations

import dataclasses
import json
import shlex
import subprocess
from pathlib import Path
from typing import Protocol

DEFAULT_SSH_OPTIONS = [
    "-o",
    "BatchMode=yes",
    "-o",
    "StrictHostKeyChecking=accept-new",
    "-o",
    "ConnectTimeout=10",
    "-o",
    "ServerAliveInterval=5",
    "-o",
    "ServerAliveCountMax=2",
]


@dataclasses.dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0


class Executor(Protocol):
    def run(self, command: str, *, stdin: str | None = None, timeout: int = 120) -> CommandResult:
        ...


class SSHError(RuntimeError):
    pass


class SSHExecutor:
    def __init__(
        self,
        target: str,
        *,
        user: str = "bootstrap",
        port: int = 22,
        key_file: str | None = None,
        extra_options: list[str] | None = None,
    ):
        self.target = target
        self.user = user
        self.port = port
        self.key_file = key_file
        self.extra_options = extra_options or []

    def _argv(self, command: str) -> list[str]:
        argv = ["ssh", *DEFAULT_SSH_OPTIONS]
        if self.key_file:
            argv.extend(["-i", str(Path(self.key_file).expanduser())])
        if self.port and self.port != 22:
            argv.extend(["-p", str(self.port)])
        argv.extend(self.extra_options)
        argv.append(f"{self.user}@{self.target}")
        # Always execute through POSIX sh so targets whose login shell is fish
        # (like Calnix hosts) can still run provisioning scripts.
        argv.append("sh -c " + shlex.quote(command))
        return argv

    def run(self, command: str, *, stdin: str | None = None, timeout: int = 120) -> CommandResult:
        argv = self._argv(command)
        try:
            completed = subprocess.run(
                argv,
                input=stdin,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
        except subprocess.TimeoutExpired as exc:
            raise SSHError(f"SSH command timed out after {timeout}s: {command}") from exc
        except OSError as exc:
            raise SSHError(f"Unable to run ssh: {exc}") from exc
        if completed.returncode == 255:
            raise SSHError((completed.stderr or completed.stdout or "ssh connection failed").strip())
        return CommandResult(completed.returncode, completed.stdout, completed.stderr)


@dataclasses.dataclass
class RemoteFacts:
    hostname: str = ""
    os_name: str = ""
    kernel: str = ""
    uid: int = 1000
    sudo_nopass: bool = False
    has_nix: bool = False
    nix_version: str = ""
    has_tailscale: bool = False
    tailscale_version: str = ""
    has_systemctl: bool = False
    tailscaled_active: bool = False
    has_curl: bool = False
    has_wget: bool = False
    is_nixos: bool = False
    tailscale_state: str = "unknown"
    tailscale_ip: str = ""
    tailscale_hostname: str = ""

    def to_dict(self) -> dict[str, object]:
        return dataclasses.asdict(self)


PROBE_SCRIPT = r"""
printf 'hostname=%s\n' "$(hostname 2>/dev/null || uname -n 2>/dev/null || true)"
printf 'os_name=%s\n' "$( (. /etc/os-release 2>/dev/null && printf '%s' "${PRETTY_NAME:-${NAME:-unknown}}") || uname -s)"
printf 'kernel=%s\n' "$(uname -r 2>/dev/null || true)"
printf 'uid=%s\n' "$(id -u 2>/dev/null || echo 1000)"
if sudo -n true >/dev/null 2>&1 || [ "$(id -u)" = "0" ]; then echo 'sudo_nopass=yes'; else echo 'sudo_nopass=no'; fi
if command -v nix >/dev/null 2>&1 || [ -x /nix/var/nix/profiles/default/bin/nix ]; then echo 'has_nix=yes'; else echo 'has_nix=no'; fi
printf 'nix_version=%s\n' "$( (command -v nix >/dev/null 2>&1 && nix --version 2>/dev/null) || (/nix/var/nix/profiles/default/bin/nix --version 2>/dev/null) || true)"
if command -v tailscale >/dev/null 2>&1 || [ -x /var/lib/tailscale/tailscale ] || [ -x /usr/bin/tailscale ]; then echo 'has_tailscale=yes'; else echo 'has_tailscale=no'; fi
printf 'tailscale_version=%s\n' "$(command -v tailscale >/dev/null 2>&1 && tailscale version 2>/dev/null | head -1 || true)"
if command -v systemctl >/dev/null 2>&1; then echo 'has_systemctl=yes'; else echo 'has_systemctl=no'; fi
if command -v systemctl >/dev/null 2>&1 && systemctl is-active tailscaled >/dev/null 2>&1; then echo 'tailscaled_active=yes'; else echo 'tailscaled_active=no'; fi
if command -v curl >/dev/null 2>&1; then echo 'has_curl=yes'; else echo 'has_curl=no'; fi
if command -v wget >/dev/null 2>&1; then echo 'has_wget=yes'; else echo 'has_wget=no'; fi
if [ -e /etc/NIXOS ]; then echo 'is_nixos=yes'; else echo 'is_nixos=no'; fi
"""


def _parse_probe(output: str) -> dict[str, str]:
    facts: dict[str, str] = {}
    for line in output.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        facts[key.strip()] = value.strip()
    return facts


def parse_tailscale_status(json_text: str) -> tuple[str, str, str]:
    """Return (backend_state, first_ip, hostname) for `tailscale status --json`."""
    try:
        data = json.loads(json_text)
    except json.JSONDecodeError:
        return "unknown", "", ""
    state = str(data.get("BackendState") or "unknown")
    self_info = data.get("Self") or {}
    ips = self_info.get("TailscaleIPs") or []
    ip = str(ips[0]) if ips else ""
    hostname = str(self_info.get("HostName") or self_info.get("DNSName") or "").split(".")[0]
    return state, ip, hostname


def probe_remote(executor: Executor) -> RemoteFacts:
    result = executor.run(PROBE_SCRIPT, timeout=30)
    if not result.ok and not result.stdout:
        raise SSHError(result.stderr.strip() or f"probe failed with exit {result.returncode}")
    values = _parse_probe(result.stdout)
    facts = RemoteFacts(
        hostname=values.get("hostname", ""),
        os_name=values.get("os_name", ""),
        kernel=values.get("kernel", ""),
        uid=int(values.get("uid") or 1000),
        sudo_nopass=values.get("sudo_nopass") == "yes",
        has_nix=values.get("has_nix") == "yes",
        nix_version=values.get("nix_version", ""),
        has_tailscale=values.get("has_tailscale") == "yes",
        tailscale_version=values.get("tailscale_version", ""),
        has_systemctl=values.get("has_systemctl") == "yes",
        tailscaled_active=values.get("tailscaled_active") == "yes",
        has_curl=values.get("has_curl") == "yes",
        has_wget=values.get("has_wget") == "yes",
        is_nixos=values.get("is_nixos") == "yes",
    )
    if facts.has_tailscale:
        status = executor.run("tailscale status --json 2>/dev/null || true", timeout=20)
        facts.tailscale_state, facts.tailscale_ip, facts.tailscale_hostname = parse_tailscale_status(
            status.stdout or ""
        )
    return facts


def privileged_command(facts: RemoteFacts, command: str) -> str:
    """Wrap a command in non-interactive privilege escalation when needed."""
    if facts.uid == 0:
        return command
    if facts.sudo_nopass:
        return f"sudo -n sh -c {shlex.quote(command)}"
    raise SSHError(
        "target requires sudo password; configure passwordless sudo or run as root over SSH"
    )


def shell_download(facts: RemoteFacts, url: str) -> str:
    if facts.has_curl:
        return f"curl --proto '=https' --tlsv1.2 -fsSL {shlex.quote(url)}"
    if facts.has_wget:
        return f"wget -qO- {shlex.quote(url)}"
    raise SSHError("target has neither curl nor wget; cannot download installer")
