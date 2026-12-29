from __future__ import annotations

import dataclasses
import os
import shlex
import time
from pathlib import Path
from typing import Callable

from .models import Target
from .remote import (
    Executor,
    RemoteFacts,
    SSHError,
    parse_tailscale_status,
    privileged_command,
    probe_remote,
    shell_download,
)

NIX_INSTALL_URL = "https://nixos.org/nix/install"
TAILSCALE_INSTALL_URL = "https://tailscale.com/install.sh"
DEFAULT_AUTH_KEY_FILE = Path("~/.config/calnix-bootstrap/tailscale-auth-key")
DEFAULT_NIX_BIN = "/nix/var/nix/profiles/default/bin/nix"


class ProvisionError(RuntimeError):
    def __init__(self, step: str, message: str):
        super().__init__(message)
        self.step = step


@dataclasses.dataclass
class ProvisionConfig:
    auth_key: str = ""
    dry_run: bool = False
    tailscale_hostname: str = ""
    wait_timeout: int = 20
    on_update: Callable[[Target], None] | None = None

    def notify(self, target: Target) -> None:
        if self.on_update:
            self.on_update(target)


def load_auth_key(path: str | Path | None = None, env_var: str = "CALNIX_TAILSCALE_AUTH_KEY") -> str:
    from_env = os.environ.get(env_var, "").strip()
    if from_env:
        return from_env
    key_path = Path(path).expanduser() if path else DEFAULT_AUTH_KEY_FILE.expanduser()
    try:
        for line in key_path.read_text().splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                return stripped
    except OSError:
        pass
    return ""


def _sanitize(text: str, secret: str) -> str:
    if secret:
        text = text.replace(secret, "***")
    return text.strip()


def _ensure_nix(target: Target, executor: Executor, facts: RemoteFacts, changed: bool, config: ProvisionConfig) -> bool:
    if facts.has_nix:
        detail = f"already installed ({facts.nix_version})" if facts.nix_version else "already installed"
        target.set_step("nix", "skipped", detail)
        config.notify(target)
        return changed

    target.set_step("nix", "running", "installing Nix")
    config.notify(target)
    download = shell_download(facts, NIX_INSTALL_URL)
    inner = f"{download} | sh -s -- --daemon --yes"
    command = privileged_command(facts, inner)
    result = executor.run(command, timeout=900)
    if not result.ok:
        raise ProvisionError("nix", result.stderr.strip() or result.stdout.strip() or "Nix installer failed")

    verify = executor.run(
        f"if command -v nix >/dev/null 2>&1; then nix --version; "
        f"elif [ -x {DEFAULT_NIX_BIN} ]; then {DEFAULT_NIX_BIN} --version; fi",
        timeout=30,
    )
    version = verify.stdout.strip().splitlines()[0] if verify.stdout.strip() else ""
    if not version:
        raise ProvisionError("nix", "Nix installer finished but nix binary was not found")
    facts.has_nix = True
    facts.nix_version = version
    target.set_step("nix", "done", f"installed {version}")
    config.notify(target)
    return True


def _ensure_tailscale(
    target: Target, executor: Executor, facts: RemoteFacts, changed: bool, config: ProvisionConfig
) -> bool:
    installed_now = False
    if facts.has_tailscale:
        target.set_step("tailscale", "skipped", facts.tailscale_version or "already installed")
    else:
        if facts.is_nixos:
            raise ProvisionError(
                "tailscale",
                "target is NixOS without Tailscale; enable services.tailscale in its configuration",
            )
        target.set_step("tailscale", "running", "installing Tailscale")
        config.notify(target)
        download = shell_download(facts, TAILSCALE_INSTALL_URL)
        result = executor.run(privileged_command(facts, f"{download} | sh"), timeout=600)
        if not result.ok:
            raise ProvisionError(
                "tailscale", result.stderr.strip() or result.stdout.strip() or "Tailscale installer failed"
            )
        facts.has_tailscale = True
        installed_now = True
        changed = True

    if facts.has_systemctl:
        active_check = executor.run("systemctl is-active tailscaled >/dev/null 2>&1", timeout=20)
        if not active_check.ok:
            target.set_step("tailscale", "running", "starting tailscaled")
            config.notify(target)
            result = executor.run(privileged_command(facts, "systemctl enable --now tailscaled"), timeout=60)
            if not result.ok:
                raise ProvisionError(
                    "tailscale", result.stderr.strip() or "failed to start tailscaled service"
                )
            changed = True
            installed_now = True
            facts.tailscaled_active = True

    if installed_now:
        target.set_step("tailscale", "done", "installed and running")
    elif facts.has_tailscale and not target.step_status("tailscale") == "skipped":
        target.set_step("tailscale", "done", "installed")
    config.notify(target)
    return changed


def _tailscale_status(executor: Executor) -> tuple[str, str, str]:
    result = executor.run("tailscale status --json 2>/dev/null || true", timeout=20)
    return parse_tailscale_status(result.stdout or "")


def _connect_tailnet(
    target: Target, executor: Executor, facts: RemoteFacts, changed: bool, config: ProvisionConfig
) -> bool:
    state, ip, hostname = _tailscale_status(executor)
    if state == "Running" and ip:
        target.tailscale_ip = ip
        target.set_step("tailnet", "skipped", f"already connected as {hostname or target.name} ({ip})")
        config.notify(target)
        return changed

    if not config.auth_key:
        target.set_step("tailnet", "needs_input", "no Tailscale auth key configured on controller")
        config.notify(target)
        return changed

    tailnet_host = config.tailscale_hostname or target.hostname or target.name
    tailnet_host = "".join(ch for ch in tailnet_host if ch.isalnum() or ch in "-_").strip("-_") or target.id
    inner = (
        "read -r CALNIX_TS_KEY; "
        f"tailscale up --auth-key=\"$CALNIX_TS_KEY\" --hostname={shlex.quote(tailnet_host)}"
    )
    command = privileged_command(facts, inner)
    target.set_step("tailnet", "running", f"joining tailnet as {tailnet_host}")
    config.notify(target)

    result = executor.run(command, stdin=config.auth_key + "\n", timeout=120)
    if not result.ok:
        stderr = _sanitize(result.stderr, config.auth_key)
        stdout = _sanitize(result.stdout, config.auth_key)
        raise ProvisionError("tailnet", stderr or stdout or "tailscale up failed")

    deadline = time.time() + max(2, config.wait_timeout)
    state, ip, hostname = _tailscale_status(executor)
    while time.time() < deadline and not (state == "Running" and ip):
        time.sleep(1.5)
        state, ip, hostname = _tailscale_status(executor)

    if not (state == "Running" and ip):
        raise ProvisionError("tailnet", f"tailscale did not come online (state={state})")

    target.tailscale_ip = ip
    target.set_step("tailnet", "done", f"connected as {hostname or tailnet_host} ({ip})")
    config.notify(target)
    return True


def provision_target(target: Target, executor: Executor, config: ProvisionConfig | None = None) -> bool:
    """Idempotently install Nix + Tailscale on one target.

    Returns True when the target was mutated. Re-running against a machine that
    already has Nix and a connected Tailscale client is a no-op.
    """
    config = config or ProvisionConfig()
    changed = False

    target.state = "running"
    target.last_attempt = time.time()
    target.reset_steps()
    target.message = "connecting"
    target.updated_at = time.time()
    config.notify(target)

    try:
        facts = probe_remote(executor)
    except (SSHError, OSError) as exc:
        target.state = "error"
        target.message = f"connection failed: {exc}"
        target.updated_at = time.time()
        config.notify(target)
        raise ProvisionError("connect", target.message) from exc

    target.hostname = facts.hostname or target.hostname
    target.message = f"{facts.os_name} ({facts.kernel})"
    target.updated_at = time.time()
    config.notify(target)

    already_setup = (
        facts.has_nix
        and facts.has_tailscale
        and facts.tailscale_state == "Running"
        and bool(facts.tailscale_ip)
    )

    if config.dry_run:
        target.set_step(
            "nix", "skipped" if facts.has_nix else "pending",
            facts.nix_version if facts.has_nix else "would install Nix",
        )
        target.set_step(
            "tailscale", "skipped" if facts.has_tailscale else "pending",
            facts.tailscale_version if facts.has_tailscale else "would install Tailscale",
        )
        if already_setup:
            target.tailscale_ip = facts.tailscale_ip
            target.set_step("tailnet", "skipped", f"already connected ({facts.tailscale_ip})")
            target.state = "already_bootstrapped"
            target.message = "already set up; no changes needed"
        elif config.auth_key:
            target.set_step("tailnet", "pending", "would join tailnet")
            target.state = "ready"
            target.message = "dry run: would bootstrap Nix and Tailscale"
        else:
            target.set_step("tailnet", "needs_input", "no Tailscale auth key configured on controller")
            target.state = "needs_input"
            target.message = "dry run: would bootstrap Nix, then needs Tailscale auth key"
        target.updated_at = time.time()
        config.notify(target)
        return False

    if already_setup:
        target.tailscale_ip = facts.tailscale_ip
        target.set_step("nix", "skipped", f"already installed ({facts.nix_version})")
        target.set_step("tailscale", "skipped", f"already installed ({facts.tailscale_version})")
        target.set_step(
            "tailnet", "skipped", f"already connected as {facts.tailscale_hostname or facts.hostname} ({facts.tailscale_ip})"
        )
        target.state = "already_bootstrapped"
        target.message = "Nix and Tailscale already present; no changes made"
        target.updated_at = time.time()
        config.notify(target)
        return False

    try:
        changed = _ensure_nix(target, executor, facts, changed, config) or changed
        target.current_step = "tailscale"
        target.updated_at = time.time()
        changed = _ensure_tailscale(target, executor, facts, changed, config) or changed
        target.current_step = "tailnet"
        target.updated_at = time.time()
        changed = _connect_tailnet(target, executor, facts, changed, config) or changed
    except ProvisionError as exc:
        target.set_step(exc.step, "failed", str(exc))
        target.state = "error"
        target.current_step = exc.step
        target.message = str(exc)
        target.updated_at = time.time()
        config.notify(target)
        raise
    except SSHError as exc:
        message = _sanitize(str(exc), config.auth_key)
        step = target.current_step or "connect"
        target.set_step(step, "failed", message)
        target.state = "error"
        target.current_step = step
        target.message = message
        target.updated_at = time.time()
        config.notify(target)
        raise ProvisionError(step, message) from exc

    target.current_step = ""
    if target.step_status("tailnet") == "needs_input":
        target.state = "needs_input"
        target.message = "Nix/Tailscale ready; add a Tailscale auth key to finish"
    else:
        target.state = "done"
        target.message = f"bootstrapped: Nix {facts.nix_version}; tailnet {target.tailscale_ip}"
    target.updated_at = time.time()
    config.notify(target)
    return changed
