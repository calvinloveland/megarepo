from __future__ import annotations

import argparse
import dataclasses
import json
import logging
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

from . import __version__
from .discovery import DEFAULT_EXISTING_HOSTS, DEFAULT_INVENTORY, discover_targets
from .models import Target, slugify
from .provisioner import ProvisionConfig, ProvisionError, load_auth_key, provision_target
from .remote import SSHError, probe_remote, SSHExecutor
from .server import BootstrapServer, ServerConfig


def _json_print(payload: object) -> None:
    print(json.dumps(payload, indent=2, sort_keys=True))


def _format_steps(target: Target) -> str:
    lines = [f"{target.name} ({target.address}) — {target.state}"]
    for step in target.steps:
        detail = f" — {step.detail}" if step.detail else ""
        lines.append(f"  [{step.status:>11}] {step.name}{detail}")
    if target.message:
        lines.append(f"  message: {target.message}")
    return "\n".join(lines)


def cmd_serve(args: argparse.Namespace) -> int:
    logging.basicConfig(
        level=getattr(logging, args.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(message)s",
    )
    existing = tuple(args.existing_host) if args.existing_host else DEFAULT_EXISTING_HOSTS
    config = ServerConfig(
        host=args.host,
        port=args.port,
        default_user=args.user,
        auth_key_file=args.auth_key_file,
        state_file=Path(args.state_file).expanduser(),
        inventory_file=Path(args.inventory_file).expanduser(),
        netboot_dir=Path(args.netboot_dir).expanduser(),
        ssh_key_file=args.ssh_key_file,
        auto_scan=not args.no_auto_scan,
        auto_bootstrap=not args.no_auto_bootstrap,
        scan_interval=args.scan_interval,
        wait_timeout=args.wait_timeout,
        existing_hosts=existing,
    )
    BootstrapServer(config).run()
    return 0


def cmd_bootstrap(args: argparse.Namespace) -> int:
    auth_key = args.auth_key or load_auth_key(args.auth_key_file)
    target = Target(
        id=slugify(args.name or args.target),
        name=args.name or args.target,
        address=args.target,
        user=args.user,
        port=args.port,
        source="cli",
    )
    executor = SSHExecutor(
        args.target,
        user=args.user,
        port=args.port,
        key_file=args.identity,
    )
    config = ProvisionConfig(
        auth_key=auth_key,
        dry_run=args.dry_run,
        tailscale_hostname=args.tailscale_hostname,
        wait_timeout=args.wait_timeout,
    )

    def progress(updated: Target) -> None:
        if args.json:
            return
        if updated.current_step:
            print(f"→ {updated.current_step}: {updated.message or ''}", file=sys.stderr)

    config.on_update = progress
    try:
        changed = provision_target(target, executor, config)
    except ProvisionError as exc:
        if args.json:
            _json_print({"ok": False, "target": target.to_public(), "error": str(exc)})
        else:
            print(_format_steps(target), file=sys.stderr)
        return 1

    if args.json:
        _json_print({"ok": target.state in ("done", "already_bootstrapped", "needs_input"), "changed": changed, "target": target.to_public()})
    else:
        print(_format_steps(target))
    if target.state in ("done", "already_bootstrapped"):
        return 0
    if target.state == "needs_input":
        return 2
    return 1


def cmd_probe(args: argparse.Namespace) -> int:
    executor = SSHExecutor(args.target, user=args.user, port=args.port, key_file=args.identity)
    try:
        facts = probe_remote(executor)
    except (SSHError, OSError) as exc:
        print(f"probe failed: {exc}", file=sys.stderr)
        return 1
    if args.json:
        _json_print(facts.to_dict())
    else:
        for key, value in facts.to_dict().items():
            print(f"{key}: {value}")
    return 0


def cmd_scan(args: argparse.Namespace) -> int:
    existing = tuple(args.existing_host) if args.existing_host else DEFAULT_EXISTING_HOSTS
    discovered = discover_targets(
        existing_hosts=existing,
        inventory_path=Path(args.inventory_file).expanduser(),
        include_mdns=not args.no_mdns,
        include_tailscale=not args.no_tailscale,
    )
    items = [dataclasses.asdict(item) for item in discovered]
    if args.json:
        _json_print({"targets": items})
    elif not items:
        print("No bootstrap targets discovered.")
    else:
        for item in items:
            print(f"{item['name']}  {item['address']}  ({item['source']})")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    url = args.url.rstrip("/") + "/api/status"
    try:
        with urlopen(url, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (URLError, OSError, json.JSONDecodeError) as exc:
        print(f"controller unreachable at {url}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        _json_print(payload)
        return 0
    summary = payload.get("summary", {})
    auth = "configured" if payload.get("auth_key_configured") else "missing"
    print(f"Controller: {payload.get('server')}  version={payload.get('version')}  auth_key={auth}")
    print(
        "Summary: "
        f"{summary.get('total', 0)} targets, {summary.get('done', 0)} done, "
        f"{summary.get('running', 0)} running, {summary.get('errors', 0)} errors"
    )
    for target in payload.get("targets", []):
        print(f"\n{target['name']} ({target['address']}) — {target['state']}")
        for step in target.get("steps", []):
            print(f"  [{step['status']:>11}] {step['name']}: {step.get('detail', '')}")
        if target.get("message"):
            print(f"  message: {target['message']}")
    devices = payload.get("devices", [])
    if devices:
        print("\nConsoles:")
        for device in devices:
            print(f"  {device.get('id')} @ {device.get('address')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="calnix-bootstrap", description="Calnix machine bootstrap controller")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    serve = subparsers.add_parser("serve", help="run the controller HTTP server + auto discovery")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=8787)
    serve.add_argument("--user", default="bootstrap", help="default SSH user for discovered targets")
    serve.add_argument("--auth-key-file", default=None)
    serve.add_argument("--state-file", default="~/.local/state/calnix-bootstrap/state.json")
    serve.add_argument("--inventory-file", default=str(DEFAULT_INVENTORY))
    serve.add_argument("--netboot-dir", default="~/.local/state/calnix-bootstrap/netboot")
    serve.add_argument("--ssh-key-file", default=None)
    serve.add_argument("--scan-interval", type=float, default=5.0)
    serve.add_argument("--wait-timeout", type=int, default=20)
    serve.add_argument("--no-auto-scan", action="store_true")
    serve.add_argument("--no-auto-bootstrap", action="store_true")
    serve.add_argument("--existing-host", action="append", default=[])
    serve.add_argument("--log-level", default="info")
    serve.set_defaults(func=cmd_serve)

    bootstrap = subparsers.add_parser("bootstrap", help="idempotently bootstrap one SSH-reachable machine")
    bootstrap.add_argument("target", help="hostname or IP address")
    bootstrap.add_argument("--name", default=None)
    bootstrap.add_argument("--user", default="bootstrap")
    bootstrap.add_argument("--port", type=int, default=22)
    bootstrap.add_argument("--identity", default=None, help="SSH private key file")
    bootstrap.add_argument("--auth-key", default="", help="Tailscale auth key (prefer file/env)")
    bootstrap.add_argument("--auth-key-file", default=None)
    bootstrap.add_argument("--tailscale-hostname", default="")
    bootstrap.add_argument("--wait-timeout", type=int, default=20)
    bootstrap.add_argument("--dry-run", action="store_true")
    bootstrap.add_argument("--json", action="store_true")
    bootstrap.set_defaults(func=cmd_bootstrap)

    probe = subparsers.add_parser("probe", help="show remote machine facts without changing anything")
    probe.add_argument("target")
    probe.add_argument("--user", default="bootstrap")
    probe.add_argument("--port", type=int, default=22)
    probe.add_argument("--identity", default=None)
    probe.add_argument("--json", action="store_true")
    probe.set_defaults(func=cmd_probe)

    scan = subparsers.add_parser("scan", help="discover bootstrap targets on mDNS/Tailscale/inventory")
    scan.add_argument("--json", action="store_true")
    scan.add_argument("--no-mdns", action="store_true")
    scan.add_argument("--no-tailscale", action="store_true")
    scan.add_argument("--inventory-file", default=str(DEFAULT_INVENTORY))
    scan.add_argument("--existing-host", action="append", default=[])
    scan.set_defaults(func=cmd_scan)

    status = subparsers.add_parser("status", help="query a running controller")
    status.add_argument("--url", default="http://127.0.0.1:8787")
    status.add_argument("--json", action="store_true")
    status.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
