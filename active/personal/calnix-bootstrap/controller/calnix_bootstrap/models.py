from __future__ import annotations

import dataclasses
import json
import os
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

STEP_NAMES = ("nix", "tailscale", "tailnet")


def slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "target"


@dataclasses.dataclass
class StepResult:
    name: str
    status: str = "pending"  # pending|running|done|skipped|failed|needs_input
    detail: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"name": self.name, "status": self.status, "detail": self.detail}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "StepResult":
        return cls(
            name=str(data.get("name", "")),
            status=str(data.get("status", "pending")),
            detail=str(data.get("detail", "")),
        )


@dataclasses.dataclass
class Target:
    id: str
    name: str
    address: str
    user: str = "bootstrap"
    port: int = 22
    source: str = "manual"
    state: str = "ready"  # ready|running|done|already_bootstrapped|needs_input|error
    current_step: str = ""
    message: str = ""
    hostname: str = ""
    tailscale_ip: str = ""
    steps: list[StepResult] = dataclasses.field(default_factory=lambda: [StepResult(n) for n in STEP_NAMES])
    updated_at: float = dataclasses.field(default_factory=time.time)
    last_attempt: float = 0.0

    def reset_steps(self) -> None:
        self.steps = [StepResult(name) for name in STEP_NAMES]
        self.current_step = ""
        self.message = ""

    def set_step(self, name: str, status: str, detail: str = "") -> None:
        for step in self.steps:
            if step.name == name:
                step.status = status
                step.detail = detail
                break
        else:
            self.steps.append(StepResult(name, status, detail))

    def step_status(self, name: str) -> str:
        for step in self.steps:
            if step.name == name:
                return step.status
        return "pending"

    def to_public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "address": self.address,
            "user": self.user,
            "port": self.port,
            "source": self.source,
            "state": self.state,
            "current_step": self.current_step,
            "message": self.message,
            "hostname": self.hostname,
            "tailscale_ip": self.tailscale_ip,
            "updated_at": self.updated_at,
            "steps": [step.to_dict() for step in self.steps],
        }

    def to_storage(self) -> dict[str, Any]:
        data = self.to_public()
        data["last_attempt"] = self.last_attempt
        return data

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Target":
        steps = [StepResult.from_dict(item) for item in data.get("steps", [])]
        if not steps:
            steps = [StepResult(name) for name in STEP_NAMES]
        return cls(
            id=str(data.get("id") or slugify(str(data.get("name") or data.get("address") or "target"))),
            name=str(data.get("name") or data.get("address") or "target"),
            address=str(data.get("address") or ""),
            user=str(data.get("user") or "bootstrap"),
            port=int(data.get("port") or 22),
            source=str(data.get("source") or "manual"),
            state=str(data.get("state") or "ready"),
            current_step=str(data.get("current_step") or ""),
            message=str(data.get("message") or ""),
            hostname=str(data.get("hostname") or ""),
            tailscale_ip=str(data.get("tailscale_ip") or ""),
            steps=steps,
            updated_at=float(data.get("updated_at") or time.time()),
            last_attempt=float(data.get("last_attempt") or 0.0),
        )


@dataclasses.dataclass
class DiscoveredTarget:
    name: str
    address: str
    user: str = "bootstrap"
    port: int = 22
    source: str = "discovered"
    hostname: str = ""


class StateStore:
    """Thread-safe JSON state shared by the HTTP server and CLI."""

    def __init__(self, path: Path | str):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.targets: dict[str, Target] = {}
        self.devices: dict[str, dict[str, Any]] = {}
        self.load()

    def load(self) -> None:
        with self.lock:
            try:
                raw = json.loads(self.path.read_text())
            except (FileNotFoundError, json.JSONDecodeError, OSError):
                return
            for item in raw.get("targets", []):
                target = Target.from_dict(item)
                self.targets[target.id] = target
            if isinstance(raw.get("devices"), dict):
                self.devices = raw["devices"]

    def save(self) -> None:
        with self.lock:
            payload = {
                "version": 1,
                "targets": [target.to_storage() for target in self.targets.values()],
                "devices": self.devices,
            }
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=self.path.name + ".", dir=str(self.path.parent))
            try:
                with os.fdopen(fd, "w") as handle:
                    json.dump(payload, handle, indent=2, sort_keys=True)
                    handle.write("\n")
                os.replace(tmp_name, self.path)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)

    def upsert_target(
        self,
        *,
        name: str,
        address: str,
        user: str = "bootstrap",
        port: int = 22,
        source: str = "manual",
        hostname: str = "",
        preserve_state: bool = True,
    ) -> tuple[Target, bool]:
        with self.lock:
            for existing in self.targets.values():
                if existing.address == address or existing.name == name:
                    changed = False
                    if existing.name != name:
                        existing.name = name
                        changed = True
                    if existing.address != address:
                        existing.address = address
                        changed = True
                    if existing.user != user:
                        existing.user = user
                        changed = True
                    if existing.port != port:
                        existing.port = port
                        changed = True
                    if hostname and existing.hostname != hostname:
                        existing.hostname = hostname
                        changed = True
                    if not preserve_state and existing.state in ("done", "already_bootstrapped", "error"):
                        existing.state = "ready"
                        existing.reset_steps()
                        changed = True
                    if changed:
                        existing.updated_at = time.time()
                        self.save()
                    return existing, False
            target_id = slugify(name)
            suffix = 2
            while target_id in self.targets:
                target_id = f"{slugify(name)}-{suffix}"
                suffix += 1
            target = Target(
                id=target_id,
                name=name,
                address=address,
                user=user,
                port=port,
                source=source,
                hostname=hostname,
            )
            self.targets[target.id] = target
            self.save()
            return target, True

    def get(self, target_id: str) -> Target | None:
        with self.lock:
            return self.targets.get(target_id)

    def find(self, identifier: str) -> Target | None:
        with self.lock:
            if identifier in self.targets:
                return self.targets[identifier]
            for target in self.targets.values():
                if identifier in (target.name, target.address, target.hostname, target.id):
                    return target
            return None

    def list_targets(self) -> list[Target]:
        with self.lock:
            return sorted(self.targets.values(), key=lambda item: (item.name, item.id))

    def remove(self, target_id: str) -> bool:
        with self.lock:
            if target_id in self.targets:
                del self.targets[target_id]
                self.save()
                return True
            return False

    def record_device(self, device_id: str, address: str, user_agent: str = "") -> None:
        with self.lock:
            self.devices[device_id] = {
                "id": device_id,
                "address": address,
                "user_agent": user_agent,
                "last_seen": time.time(),
            }
            self.save()

    def summary(self) -> dict[str, int]:
        with self.lock:
            targets = list(self.targets.values())
        return {
            "total": len(targets),
            "done": sum(1 for t in targets if t.state in ("done", "already_bootstrapped")),
            "running": sum(1 for t in targets if t.state == "running"),
            "errors": sum(1 for t in targets if t.state == "error"),
            "waiting": sum(1 for t in targets if t.state in ("ready", "needs_input", "discovered")),
        }
