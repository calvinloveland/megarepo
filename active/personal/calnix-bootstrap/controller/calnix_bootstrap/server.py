from __future__ import annotations

import dataclasses
import html
import json
import logging
import socket
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from . import __version__
from .discovery import (
    DEFAULT_BOOTSTRAP_NAMES,
    DEFAULT_EXISTING_HOSTS,
    DEFAULT_INVENTORY,
    discover_targets,
)
from .models import StateStore, Target
from .provisioner import ProvisionConfig, ProvisionError, load_auth_key, provision_target
from .remote import SSHExecutor
from .sysinfo import collect_system_status

LOG = logging.getLogger("calnix_bootstrap")


@dataclasses.dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 8787
    default_user: str = "bootstrap"
    auth_key_file: str | None = None
    state_file: Path = dataclasses.field(
        default_factory=lambda: Path("~/.local/state/calnix-bootstrap/state.json").expanduser()
    )
    inventory_file: Path = dataclasses.field(default_factory=lambda: DEFAULT_INVENTORY.expanduser())
    netboot_dir: Path = dataclasses.field(
        default_factory=lambda: Path("~/.local/state/calnix-bootstrap/netboot").expanduser()
    )
    ssh_key_file: str | None = None
    auto_scan: bool = True
    auto_bootstrap: bool = True
    scan_interval: float = 5.0
    retry_cooldown: float = 60.0
    wait_timeout: int = 20
    existing_hosts: tuple[str, ...] = DEFAULT_EXISTING_HOSTS


class BootstrapServer:
    def __init__(self, config: ServerConfig | None = None):
        self.config = config or ServerConfig()
        self.store = StateStore(self.config.state_file)
        self._jobs: dict[str, threading.Thread] = {}
        self._jobs_lock = threading.Lock()
        self._stop = threading.Event()
        self._auto_thread: threading.Thread | None = None
        self._last_scan = 0.0
        self._scan_lock = threading.Lock()
        self._status_cache: tuple[float, dict[str, Any]] = (0.0, {})
        self._status_lock = threading.Lock()

    def auth_key(self) -> str:
        return load_auth_key(self.config.auth_key_file)

    def is_running(self, target_id: str) -> bool:
        with self._jobs_lock:
            thread = self._jobs.get(target_id)
            return bool(thread and thread.is_alive())

    def start_target(self, target_id: str) -> bool:
        with self._jobs_lock:
            existing = self._jobs.get(target_id)
            if existing and existing.is_alive():
                return False
            thread = threading.Thread(
                target=self._run_target,
                args=(target_id,),
                name=f"bootstrap-{target_id}",
                daemon=True,
            )
            self._jobs[target_id] = thread
            thread.start()
            return True

    def _run_target(self, target_id: str) -> None:
        target = self.store.get(target_id)
        if not target:
            return
        executor = SSHExecutor(
            target.address,
            user=target.user,
            port=target.port,
            key_file=self.config.ssh_key_file,
        )
        auth_key = self.auth_key()

        def on_update(_target: Target) -> None:
            self.store.save()

        config = ProvisionConfig(
            auth_key=auth_key,
            wait_timeout=self.config.wait_timeout,
            on_update=on_update,
        )
        LOG.info("bootstrap start target=%s address=%s user=%s", target.id, target.address, target.user)
        try:
            changed = provision_target(target, executor, config)
            LOG.info("bootstrap finished target=%s state=%s changed=%s", target.id, target.state, changed)
        except ProvisionError as exc:
            LOG.warning("bootstrap failed target=%s step=%s error=%s", target.id, exc.step, exc)
        except Exception as exc:  # pragma: no cover - defensive daemon guard
            target.state = "error"
            target.message = f"unexpected controller error: {exc}"
            target.updated_at = time.time()
            LOG.exception("unexpected bootstrap error target=%s", target.id)
        finally:
            self.store.save()
            with self._jobs_lock:
                self._jobs.pop(target_id, None)

    def _should_auto_bootstrap(self, target: Target, now: float) -> bool:
        if not self.config.auto_bootstrap:
            return False
        if now - target.last_attempt < self.config.retry_cooldown:
            return False
        name = target.name.lower()
        looks_like_bootstrap = any(marker in name for marker in DEFAULT_BOOTSTRAP_NAMES)
        from_inventory = target.source == "inventory"
        if target.source not in ("mdns", "tailscale", "inventory"):
            return False
        if not (looks_like_bootstrap or from_inventory):
            return False
        if target.state == "ready":
            return True
        return target.state == "needs_input" and bool(self.auth_key())

    def scan_and_maybe_bootstrap(self) -> dict[str, Any]:
        with self._scan_lock:
            discovered = discover_targets(
                existing_hosts=self.config.existing_hosts,
                inventory_path=self.config.inventory_file,
            )
            now = time.time()
            self._last_scan = now
            added = 0
            started = 0
            for item in discovered:
                target, created = self.store.upsert_target(
                    name=item.name,
                    address=item.address,
                    user=item.user or self.config.default_user,
                    port=item.port,
                    source=item.source,
                    hostname=item.hostname,
                )
                if created:
                    added += 1
                    LOG.info("discovered target=%s address=%s source=%s", target.name, target.address, item.source)
                if self._should_auto_bootstrap(target, now) and not self.is_running(target.id):
                    if self.start_target(target.id):
                        started += 1
            return {"discovered": len(discovered), "added": added, "started": started}

    def _auto_loop(self) -> None:
        while not self._stop.is_set():
            try:
                if self.config.auto_scan:
                    self.scan_and_maybe_bootstrap()
            except Exception:  # pragma: no cover - keep daemon alive
                LOG.exception("auto scan failed")
            self._stop.wait(max(1.0, self.config.scan_interval))

    def start_auto_loop(self) -> None:
        if self._auto_thread and self._auto_thread.is_alive():
            return
        self._auto_thread = threading.Thread(target=self._auto_loop, name="auto-scan", daemon=True)
        self._auto_thread.start()

    def stop(self) -> None:
        self._stop.set()

    def status_payload(self, device_id: str | None = None, remote_addr: str = "", user_agent: str = "") -> dict[str, Any]:
        if device_id:
            self.store.record_device(device_id, remote_addr, user_agent)
        targets = [target.to_public() for target in self.store.list_targets()[:12]]
        with self.store.lock:
            devices = list(self.store.devices.values())
        return {
            "ok": True,
            "version": __version__,
            "server": socket.gethostname(),
            "updated_at": time.time(),
            "auth_key_configured": bool(self.auth_key()),
            "auto_bootstrap": self.config.auto_bootstrap,
            "netboot_available": self.netboot_available(),
            "system": self.system_status(),
            "summary": self.store.summary(),
            "targets": targets,
            "devices": devices[-6:],
        }

    def netboot_available(self) -> bool:
        required = ("boot.ipxe", "bzImage", "initrd")
        return all((self.config.netboot_dir / name).is_file() for name in required)

    def system_status(self) -> dict[str, Any]:
        now = time.time()
        with self._status_lock:
            cached_at, cached = self._status_cache
            if cached and now - cached_at < 5.0:
                return cached
            fresh = collect_system_status()
            self._status_cache = (now, fresh)
            return fresh

    def create_http_server(self) -> ThreadingHTTPServer:
        server_ref = self

        class Handler(BaseHTTPRequestHandler):
            server_version = f"CalnixBootstrap/{__version__}"

            def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
                if self.path.startswith("/api/status"):
                    return
                LOG.info("%s %s", self.address_string(), format % args)

            def _send_json(self, status: int, payload: dict[str, Any]) -> None:
                body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)

            def _send_html(self, status: int, body_text: str) -> None:
                body = body_text.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)

            def _read_body(self) -> dict[str, Any]:
                raw_length = self.headers.get("Content-Length") or "0"
                try:
                    length = min(int(raw_length), 65536)
                except ValueError:
                    length = 0
                data = self.rfile.read(length) if length else b""
                content_type = self.headers.get("Content-Type", "")
                if "application/json" in content_type:
                    try:
                        parsed = json.loads(data.decode("utf-8") or "{}")
                        return parsed if isinstance(parsed, dict) else {}
                    except json.JSONDecodeError:
                        return {}
                parsed_form = parse_qs(data.decode("utf-8", "replace"), keep_blank_values=True)
                return {key: values[-1] for key, values in parsed_form.items()}

            def do_GET(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                query = parse_qs(parsed.query)
                if path == "/api/health":
                    self._send_json(HTTPStatus.OK, {"ok": True, "version": __version__})
                    return
                if path == "/api/status":
                    device_id = (query.get("device") or [None])[0]
                    payload = server_ref.status_payload(
                        device_id=device_id,
                        remote_addr=self.client_address[0],
                        user_agent=self.headers.get("User-Agent", ""),
                    )
                    self._send_json(HTTPStatus.OK, payload)
                    return
                if path == "/api/targets":
                    self._send_json(
                        HTTPStatus.OK,
                        {"targets": [target.to_public() for target in server_ref.store.list_targets()]},
                    )
                    return
                if path in ("/", "/index.html"):
                    self._send_html(HTTPStatus.OK, dashboard_html())
                    return
                if path == "/favicon.ico":
                    self.send_response(HTTPStatus.NO_CONTENT)
                    self.end_headers()
                    return
                if path.startswith("/netboot/"):
                    filename = path[len("/netboot/") :]
                    if not filename or "/" in filename or filename.startswith("."):
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                        return
                    file_path = server_ref.config.netboot_dir / filename
                    if not file_path.is_file():
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})
                        return
                    content_type = (
                        "text/plain; charset=utf-8"
                        if file_path.suffix in (".ipxe", ".txt")
                        else "application/octet-stream"
                    )
                    size = file_path.stat().st_size
                    self.send_response(HTTPStatus.OK)
                    self.send_header("Content-Type", content_type)
                    self.send_header("Content-Length", str(size))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    try:
                        with file_path.open("rb") as handle:
                            while True:
                                chunk = handle.read(1024 * 128)
                                if not chunk:
                                    break
                                self.wfile.write(chunk)
                    except (BrokenPipeError, ConnectionResetError):
                        return
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

            def do_POST(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                body = self._read_body()
                if path == "/api/scan":
                    result = server_ref.scan_and_maybe_bootstrap()
                    payload = server_ref.status_payload()
                    payload["scan"] = result
                    self._send_json(HTTPStatus.OK, payload)
                    return
                if path == "/api/targets":
                    address = str(body.get("address") or "").strip()
                    if not address:
                        self._send_json(HTTPStatus.BAD_REQUEST, {"error": "address is required"})
                        return
                    name = str(body.get("name") or address).strip()
                    try:
                        port = int(body.get("port") or 22)
                    except (TypeError, ValueError):
                        port = 22
                    user = str(body.get("user") or server_ref.config.default_user).strip()
                    target, created = server_ref.store.upsert_target(
                        name=name,
                        address=address,
                        user=user,
                        port=port,
                        source="manual",
                        hostname=str(body.get("hostname") or ""),
                    )
                    auto = str(body.get("bootstrap") or "").lower() in ("1", "true", "yes", "on")
                    if auto and not server_ref.is_running(target.id):
                        server_ref.start_target(target.id)
                    self._send_json(HTTPStatus.CREATED, {"created": created, "target": target.to_public()})
                    return
                if path == "/api/bootstrap":
                    identifier = str(body.get("id") or body.get("name") or body.get("address") or "").strip()
                    target = server_ref.store.find(identifier)
                    if not target:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown target: {identifier}"})
                        return
                    started = server_ref.start_target(target.id)
                    self._send_json(
                        HTTPStatus.ACCEPTED,
                        {"started": started, "target": target.to_public()},
                    )
                    return
                if path.startswith("/api/targets/") and path.endswith("/bootstrap"):
                    target_id = path[len("/api/targets/") : -len("/bootstrap")].strip("/")
                    target = server_ref.store.find(target_id)
                    if not target:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown target: {target_id}"})
                        return
                    started = server_ref.start_target(target.id)
                    self._send_json(
                        HTTPStatus.ACCEPTED,
                        {"started": started, "target": target.to_public()},
                    )
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

            def do_DELETE(self) -> None:  # noqa: N802
                parsed = urlparse(self.path)
                path = parsed.path
                if path.startswith("/api/targets/"):
                    target_id = path[len("/api/targets/") :].strip("/")
                    target = server_ref.store.find(target_id)
                    if not target:
                        self._send_json(HTTPStatus.NOT_FOUND, {"error": f"unknown target: {target_id}"})
                        return
                    if server_ref.is_running(target.id):
                        self._send_json(HTTPStatus.CONFLICT, {"error": "target is currently bootstrapping"})
                        return
                    server_ref.store.remove(target.id)
                    self._send_json(HTTPStatus.OK, {"removed": target.id})
                    return
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "not found"})

        return ThreadingHTTPServer((self.config.host, self.config.port), Handler)

    def run(self) -> None:
        self.start_auto_loop()
        httpd = self.create_http_server()
        LOG.info("calnix-bootstrap controller listening on http://%s:%s", *httpd.server_address[:2])
        try:
            httpd.serve_forever()
        finally:
            self.stop()
            httpd.server_close()


def _dashboard_template() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Calnix Bootstrap</title>
<style>
  :root { color-scheme: dark; --bg:#0b1220; --card:#121c2e; --line:#24344f; --fg:#e6edf7; --muted:#93a4bf; --ok:#37d67a; --warn:#ffbb33; --bad:#ff5d5d; --accent:#5aa9ff; }
  * { box-sizing: border-box; }
  body { margin:0; font-family:ui-sans-serif,system-ui,sans-serif; background:var(--bg); color:var(--fg); padding:24px; }
  header { display:flex; align-items:baseline; gap:12px; margin-bottom:20px; }
  h1 { font-size:22px; margin:0; letter-spacing:.4px; }
  .muted { color:var(--muted); font-size:13px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:16px; }
  .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }
  .row { display:flex; justify-content:space-between; gap:10px; align-items:center; }
  .badge { display:inline-block; padding:2px 8px; border-radius:999px; font-size:12px; background:#1e2c44; border:1px solid var(--line); }
  .state-done, .state-already_bootstrapped { color:var(--ok); border-color:#1f6b43; }
  .state-running { color:var(--accent); border-color:#2c5688; }
  .state-error, .state-failed { color:var(--bad); border-color:#7a2d2d; }
  .state-needs_input, .state-ready { color:var(--warn); border-color:#755c21; }
  .steps { margin:12px 0 0; padding:0; list-style:none; display:grid; gap:6px; font-size:13px; }
  .steps li { display:flex; gap:8px; align-items:baseline; }
  .dot { width:9px; height:9px; border-radius:50%; background:#46536a; flex:0 0 auto; margin-top:4px; }
  .dot.done { background:var(--ok); } .dot.skipped { background:#607089; } .dot.running { background:var(--accent); } .dot.failed, .dot.needs_input { background:var(--warn); } .dot.failed { background:var(--bad); }
  button, input, select { font:inherit; color:var(--fg); background:#0e1727; border:1px solid var(--line); border-radius:8px; padding:8px 10px; }
  button { cursor:pointer; background:#1c2c47; }
  button:hover { border-color:var(--accent); }
  form.add { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  form.add .full { grid-column:1 / -1; }
  pre { white-space:pre-wrap; word-break:break-word; font-size:12px; color:var(--muted); margin:0; }
  footer { margin-top:18px; display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
</style>
</head>
<body>
<header>
  <h1>Calnix Bootstrap</h1>
  <span class="muted" id="subtitle">loading…</span>
</header>
<div class="grid">
  <section class="card">
    <div class="row"><strong>Controller</strong><span class="badge" id="auth-badge">checking</span></div>
    <p class="muted" id="summary" style="margin:10px 0 0">—</p>
    <p class="muted" id="devices" style="margin:8px 0 0">No console seen yet</p>
    <footer>
      <button onclick="scan()">Scan network</button>
      <button onclick="refresh()">Refresh</button>
    </footer>
  </section>
  <section class="card">
    <div class="row"><strong>Add target manually</strong><span class="muted">SSH reachable machine</span></div>
    <form class="add" style="margin-top:12px" onsubmit="addTarget(event)">
      <input id="name" placeholder="name (e.g. newbox)" />
      <input id="address" placeholder="address or IP" required />
      <input id="user" placeholder="ssh user (bootstrap)" value="bootstrap" />
      <input id="port" placeholder="port (22)" value="22" />
      <label class="muted full"><input type="checkbox" id="autostart" checked /> start bootstrap immediately</label>
      <button type="submit" class="full">Add target</button>
    </form>
  </section>
</div>
<h2 style="font-size:16px;margin:24px 0 10px">Targets</h2>
<div class="grid" id="targets"></div>
<script>
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function stepDot(status){ return `<span class="dot ${esc(status)}"></span>`; }
async function refresh(){
  const res = await fetch('/api/status');
  const data = await res.json();
  document.getElementById('subtitle').textContent = `${data.server} • v${data.version} • auto=${data.auto_bootstrap ? 'on' : 'off'}`;
  const auth = document.getElementById('auth-badge');
  auth.textContent = data.auth_key_configured ? 'Tailscale key ready' : 'Tailscale key missing';
  auth.className = 'badge ' + (data.auth_key_configured ? 'state-done' : 'state-needs_input');
  document.getElementById('summary').textContent = `${data.summary.total} targets • ${data.summary.done} done • ${data.summary.running} running • ${data.summary.errors} errors`;
  const devs = data.devices || [];
  document.getElementById('devices').textContent = devs.length ? 'Console: ' + devs.map(d => `${d.id} @ ${d.address}`).join(', ') : 'No console seen yet';
  const wrap = document.getElementById('targets');
  if (!data.targets.length) { wrap.innerHTML = '<div class="card muted">No targets yet. Boot a Calnix bootstrap machine on the network or add one manually.</div>'; return; }
  wrap.innerHTML = data.targets.map(t => `
    <article class="card">
      <div class="row">
        <div><strong>${esc(t.name)}</strong><div class="muted">${esc(t.address)} • ${esc(t.user)}@${esc(t.port)}</div></div>
        <span class="badge state-${esc(t.state)}">${esc(t.state)}</span>
      </div>
      <ul class="steps">${(t.steps||[]).map(s => `<li>${stepDot(s.status)}<span><strong>${esc(s.name)}</strong> ${esc(s.detail)}</span></li>`).join('')}</ul>
      <p class="muted" style="margin:10px 0 0">${esc(t.message)}</p>
      <footer>
        <button onclick="boot('${esc(t.id)}')">Bootstrap</button>
        <button onclick="removeTarget('${esc(t.id)}')">Forget</button>
      </footer>
    </article>`).join('');
}
async function scan(){ await fetch('/api/scan',{method:'POST'}); refresh(); }
async function boot(id){ await fetch('/api/bootstrap',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id})}); refresh(); }
async function removeTarget(id){ await fetch('/api/targets/'+encodeURIComponent(id),{method:'DELETE'}); refresh(); }
async function addTarget(ev){
  ev.preventDefault();
  const payload = { name: document.getElementById('name').value, address: document.getElementById('address').value,
    user: document.getElementById('user').value || 'bootstrap', port: document.getElementById('port').value || 22,
    bootstrap: document.getElementById('autostart').checked };
  await fetch('/api/targets',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  ev.target.reset();
  refresh();
}
refresh();
setInterval(refresh, 2000);
</script>
</body>
</html>
"""


def dashboard_html() -> str:
    return _dashboard_template()
