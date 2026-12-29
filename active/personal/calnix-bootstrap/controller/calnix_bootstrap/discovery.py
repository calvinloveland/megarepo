from __future__ import annotations

import json
import os
import random
import socket
import struct
import subprocess
import time
from pathlib import Path

from .models import DiscoveredTarget

DEFAULT_EXISTING_HOSTS = ("1337book", "thinker", "haswell")
DEFAULT_BOOTSTRAP_NAMES = ("calnix-bootstrap", "bootstrap")
DEFAULT_INVENTORY = Path("~/.config/calnix-bootstrap/inventory.json")


def _encode_name(name: str) -> bytes:
    out = b""
    for label in name.rstrip(".").split("."):
        encoded = label.encode("utf-8")
        out += bytes([len(encoded)]) + encoded
    return out + b"\x00"


def _decode_name(packet: bytes, offset: int) -> tuple[str, int]:
    labels: list[str] = []
    jumped = False
    end_offset = offset
    visited: set[int] = set()
    while True:
        if offset >= len(packet):
            break
        length = packet[offset]
        if length == 0:
            offset += 1
            if not jumped:
                end_offset = offset
            break
        if length & 0xC0 == 0xC0:
            if offset + 1 >= len(packet):
                break
            pointer = ((length & 0x3F) << 8) | packet[offset + 1]
            if not jumped:
                end_offset = offset + 2
            if pointer in visited or pointer >= len(packet):
                break
            visited.add(pointer)
            offset = pointer
            jumped = True
            continue
        offset += 1
        label = packet[offset : offset + length].decode("utf-8", "replace")
        labels.append(label)
        offset += length
        if not jumped:
            end_offset = offset
    return ".".join(labels), end_offset


def parse_mdns_a_response(packet: bytes, wanted_name: str) -> list[str]:
    """Extract IPv4 addresses for `wanted_name` from an mDNS response."""
    if len(packet) < 12:
        return []
    _, flags, qdcount, ancount, _, _ = struct.unpack("!HHHHHH", packet[:12])
    if not (flags & 0x8000):
        return []
    offset = 12
    for _ in range(qdcount):
        _, offset = _decode_name(packet, offset)
        offset += 4
    wanted = wanted_name.rstrip(".").lower()
    addresses: list[str] = []
    for _ in range(ancount):
        name, offset = _decode_name(packet, offset)
        if offset + 10 > len(packet):
            break
        rtype, rclass, ttl, rdlength = struct.unpack("!HHIH", packet[offset : offset + 10])
        offset += 10
        rdata = packet[offset : offset + rdlength]
        offset += rdlength
        if rtype == 1 and rdlength == 4 and name.rstrip(".").lower() == wanted:
            addresses.append(socket.inet_ntoa(rdata))
    return addresses


def mdns_resolve_ipv4(name: str, timeout: float = 1.5) -> list[str]:
    """Resolve a `.local` name with a tiny dependency-free mDNS query."""
    query_id = random.randint(0, 0xFFFF)
    question = _encode_name(name) + struct.pack("!HH", 1, 1)
    packet = struct.pack("!HHHHHH", query_id, 0, 1, 0, 0, 0) + question
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    found: list[str] = []
    try:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        sock.settimeout(0.25)
        sock.sendto(packet, ("224.0.0.251", 5353))
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                data, _ = sock.recvfrom(9000)
            except socket.timeout:
                continue
            for address in parse_mdns_a_response(data, name):
                if address not in found:
                    found.append(address)
            if found:
                break
    except OSError:
        return found
    finally:
        sock.close()
    return found


def resolve_mdns_name(name: str) -> list[str]:
    addresses: list[str] = []
    try:
        for info in socket.getaddrinfo(name, None, socket.AF_INET):
            address = info[4][0]
            if address not in addresses:
                addresses.append(address)
    except socket.gaierror:
        pass
    if not addresses:
        addresses.extend(mdns_resolve_ipv4(name))
    return addresses


def _local_hostnames() -> set[str]:
    hostnames = {socket.gethostname().lower()}
    try:
        hostnames.add(socket.getfqdn().lower().split(".")[0])
    except OSError:
        pass
    return hostnames


def discover_mdns(
    names: tuple[str, ...] = ("calnix-bootstrap.local", "calnix-bootstrap"),
) -> list[DiscoveredTarget]:
    results: list[DiscoveredTarget] = []
    local = _local_hostnames()
    for name in names:
        short = name.split(".")[0]
        if short.lower() in local:
            continue
        for address in resolve_mdns_name(name):
            if address.startswith("127."):
                continue
            results.append(
                DiscoveredTarget(
                    name=short,
                    address=address,
                    user="bootstrap",
                    port=22,
                    source="mdns",
                    hostname=short,
                )
            )
            break
    return results


def discover_tailscale(existing_hosts: tuple[str, ...] = DEFAULT_EXISTING_HOSTS) -> list[DiscoveredTarget]:
    try:
        completed = subprocess.run(
            ["tailscale", "status", "--json"], capture_output=True, text=True, timeout=15, check=False
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    if completed.returncode != 0 or not completed.stdout.strip():
        return []
    try:
        data = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return []
    local = _local_hostnames()
    skip = {host.lower() for host in existing_hosts} | local
    results: list[DiscoveredTarget] = []
    peers = data.get("Peer") or {}
    for peer in peers.values():
        hostname = str(peer.get("HostName") or "").lower()
        dns_name = str(peer.get("DNSName") or "").lower()
        if hostname in skip:
            continue
        if not any(marker in hostname or marker in dns_name for marker in DEFAULT_BOOTSTRAP_NAMES):
            continue
        ips = peer.get("TailscaleIPs") or []
        address = str(ips[0]) if ips else ""
        if not address:
            continue
        results.append(
            DiscoveredTarget(
                name=hostname or dns_name.split(".")[0] or address,
                address=address,
                user="bootstrap",
                port=22,
                source="tailscale",
                hostname=hostname,
            )
        )
    return results


def discover_inventory(path: str | Path | None = None) -> list[DiscoveredTarget]:
    inventory_path = Path(path).expanduser() if path else DEFAULT_INVENTORY.expanduser()
    try:
        raw = json.loads(inventory_path.read_text())
    except (OSError, json.JSONDecodeError):
        return []
    items = raw.get("targets", raw) if isinstance(raw, dict) else raw
    if not isinstance(items, list):
        return []
    results: list[DiscoveredTarget] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        address = str(item.get("address") or item.get("host") or "").strip()
        if not address:
            continue
        name = str(item.get("name") or address)
        results.append(
            DiscoveredTarget(
                name=name,
                address=address,
                user=str(item.get("user") or "bootstrap"),
                port=int(item.get("port") or 22),
                source="inventory",
                hostname=str(item.get("hostname") or ""),
            )
        )
    return results


def discover_targets(
    *,
    existing_hosts: tuple[str, ...] = DEFAULT_EXISTING_HOSTS,
    inventory_path: str | Path | None = None,
    include_mdns: bool = True,
    include_tailscale: bool = True,
) -> list[DiscoveredTarget]:
    discovered: list[DiscoveredTarget] = []
    seen = set()
    sources: list[DiscoveredTarget] = []
    if include_tailscale:
        sources.extend(discover_tailscale(existing_hosts))
    if include_mdns:
        sources.extend(discover_mdns())
    sources.extend(discover_inventory(inventory_path))
    for item in sources:
        key = item.address or item.name
        if key in seen:
            continue
        seen.add(key)
        discovered.append(item)
    return discovered
