# Calnix Bootstrap Console

Turns a yellow ESP32-2432S028R display board ("Cheap Yellow Display", CH340 USB-serial, 2.8" 240x320 ILI9341) into a physical bootstrap console for Calnix machines.

The ESP32 is the **console** — WiFi onboarding, live status display, touch controls, QR-free small screen UI and local web UI. The actual machine provisioning runs on the **controller** (`1337book` or any Calnix host) as an idempotent SSH service:

1. Probe the target (OS, sudo, Nix, Tailscale state).
2. Install Nix only if missing.
3. Install/start Tailscale only if missing/inactive.
4. Join the tailnet only if not already `Running` with an IP.
5. Report progress to the ESP32 and the controller web dashboard.

No Tailscale auth key is ever stored in firmware or git. The controller reads it from `~/.config/calnix-bootstrap/tailscale-auth-key` or `CALNIX_TAILSCALE_AUTH_KEY`.

## Project Layout

- `controller/` — Python 3.11+ controller (`calnix-bootstrap` CLI + HTTP server), stdlib-only.
- `firmware/` — PlatformIO firmware for the CYD (Arduino framework, TFT_eSPI, ArduinoJson).
- `deploy/calnix-bootstrapd.service` — systemd user unit template.
- `scripts/install_user_service.py` — resolves paths and installs/enables the user service.
- `scripts/provision_device.py` — sends WiFi/controller settings to the ESP32 over USB serial and flashes if needed.

## Idempotency / Safety

Running the bootstrapper on a machine already in the network is a no-op:

- Existing Nix install is left untouched.
- Existing Tailscale install/daemon is left untouched.
- If `tailscale status --json` reports `Running` with a tailnet IP, `tailscale up` is never invoked.
- Fully configured targets end as `already_bootstrapped` with `changed=false` and all steps `skipped`.
- Auto-discovery scans only mDNS `calnix-bootstrap.local`, Tailscale peers named `calnix-bootstrap*`, and an explicit inventory file. Existing hosts (`1337book`, `thinker`, `haswell`) are excluded by default.

## Controller Quick Start

Run tests:

```bash
cd controller
PYTHONPATH=. pytest -q
```

Manual bootstrap of a reachable machine:

```bash
# 1. store a one-time/reusable tailnet auth key locally (not in git)
install -d -m 700 ~/.config/calnix-bootstrap
printf '%s\n' 'tskey-auth-...' > ~/.config/calnix-bootstrap/tailscale-auth-key
chmod 600 ~/.config/calnix-bootstrap/tailscale-auth-key

# 2. check what the controller sees (no mutation)
PYTHONPATH=. python3 -m calnix_bootstrap probe 192.168.1.50 --user bootstrap
PYTHONPATH=. python3 -m calnix_bootstrap bootstrap 192.168.1.50 --user bootstrap --dry-run

# 3. bootstrap for real
PYTHONPATH=. python3 -m calnix_bootstrap bootstrap 192.168.1.50 --user bootstrap
```

Install and start the controller user service:

```bash
python3 scripts/install_user_service.py
systemctl --user status calnix-bootstrapd
```

Then open `http://127.0.0.1:8787/` for the controller dashboard.

The controller automatically discovers new bootstrap hosts on:

- mDNS: `calnix-bootstrap.local`
- Tailscale peers with `calnix-bootstrap`/`bootstrap` in the name
- `~/.config/calnix-bootstrap/inventory.json` (`{"targets":[{"name":"newbox","address":"192.168.1.50","user":"bootstrap"}]}`)

## Firmware Build + Flash

```bash
cd firmware
nix shell nixpkgs#platformio -c pio run -e cyd
nix shell nixpkgs#platformio -c pio run -e cyd -t upload --upload-port /dev/ttyUSB0
```

The board is flashed without erasing NVS. Configure it over USB serial (`115200`) or the captive portal:

- Captive portal: if no WiFi credentials are stored, the display starts an open AP `calnix-bootstrap-<mac4>` at `http://192.168.4.1/`.
- Serial key=value commands: `ssid=...`, `pass=...`, `controller=http://192.168.1.234:8787`, `device=cyd-01`, then `save` and `reboot`. `status` prints current state.

Convenience wrapper:

```bash
python3 scripts/provision_device.py --port /dev/ttyUSB0 --ssid YourWiFi --controller http://192.168.1.234:8787 --device cyd-01 --flash
```

The script prompts for the WiFi password without echoing it (or accepts `--password-env`), sends the serial settings, reboots the board, and verifies that the controller receives console polls (`GET /api/status?device=...`).

## ESP32 Firmware Behavior

- Captive portal setup when WiFi missing or join times out.
- Polls controller `/api/status?device=<name>` every 2 seconds.
- Displays controller connectivity, auth-key status, target list, per-step Nix/Tailscale/tailnet state, and errors.
- Status screensaver when idle: after 12s without an active bootstrap it cycles every 6s through
  clock/controller overview, system resource bars (load/RAM/disk), tailnet peer online state,
  and bootstrap readiness/target summary. Any touch wakes the normal bootstrap console.
- Touch footer: `SCAN` (trigger discovery), `NEXT` (cycle targets), `BOOT` (trigger selected target).
- Local web UI at the console IP (`/`) mirrors status; `/config` changes WiFi/controller settings.
- RGB LED: blue setup, yellow connecting, green ready/done, cyan bootstrapping, red error/offline.

Controller `/api/status` includes a cached `system` snapshot (hostname, uptime, load, memory/disk
percentages, local time/date, and tailnet peers with online state) used by the screensaver.

## Controller API (used by console)

- `GET /api/health`
- `GET /api/status?device=<name>` — compact status JSON for the display + records device last-seen
- `GET /api/targets`
- `POST /api/scan` — discover now and auto-start safe targets
- `POST /api/targets` — add `{name,address,user,port,bootstrap}`
- `POST /api/bootstrap` — `{id}` or `{name}` or `{address}`
- `DELETE /api/targets/<id>`

## Calnix Bootstrap Image Integration

The existing `hosts/bootstrap-image` live image publishes mDNS `calnix-bootstrap.local`, enables key-only SSH for the controller key, and now also enables the Tailscale service/package so the controller can run `tailscale up --auth-key` over SSH as soon as the live machine appears on the LAN. The controller then verifies the machine is on the tailnet and reports the tailnet IP on the ESP32 display.

## PXE / Netboot on the LAN

The controller host can also netboot a blank machine that is wired into the same LAN
(the router keeps serving DHCP; dnsmasq only acts as a proxyDHCP/PXE boot server):

- NixOS module: `modules/bootstrap-pxe.nix` (enabled on `1337book` in this repo).
  It runs dnsmasq in proxy-DHCP mode on `wlp0s20f3`, serves `ipxe.efi`/`undionly.kpxe`
  over TFTP, and points iPXE at `http://192.168.1.234:8787/netboot/boot.ipxe`.
- Netboot image: `bootstrap-netboot` NixOS configuration + `nix build .#bootstrap-netboot`
  produces `bzImage`, `initrd`, and `netboot.ipxe`.
- Controller HTTP serves staged files from `~/.local/state/calnix-bootstrap/netboot` at
  `/netboot/<file>` (check `netboot_available` in `GET /api/status`).
- Stage the build with:

```bash
cd active/personal/calnix
nix build .#bootstrap-netboot --out-link /tmp/netboot-result
install -d ~/.local/state/calnix-bootstrap/netboot
cp -L /tmp/netboot-result/bzImage /tmp/netboot-result/initrd ~/.local/state/calnix-bootstrap/netboot/
# Generate boot.ipxe from netboot.ipxe with absolute http://<controller>:8787/netboot URLs
```

Enable network boot (PXE IPv4) on the target for UEFI (Secure Boot must be off unless
using signed boot files). The ESP32 console shows the target once the live NixOS image
comes up and announces `calnix-bootstrap.local`; the controller then completes the
idempotent Nix/Tailscale provisioning (Tailscale auth key required for the tailnet step).
