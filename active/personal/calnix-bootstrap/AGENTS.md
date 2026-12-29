# AGENTS.md

Project-local guidance for `active/personal/calnix-bootstrap`.

## Start Here

- Read the project docs at `docs/index.md`.
- Follow the megarepo root `AGENTS.md` and `PHILOSOPHY.md`.

## Layout

- `controller/` — Python controller service + CLI that performs idempotent Nix/Tailscale provisioning over SSH.
- `firmware/` — PlatformIO firmware for the ESP32-2432S028R ("Cheap Yellow Display") bootstrap console.
- `deploy/` — systemd user service template and install helper.
- `scripts/` — deployment helpers.

## Safety Contract

Provisioning is intentionally idempotent:

- Probe the target before changing anything.
- Skip Nix when a `nix` binary already exists.
- Skip Tailscale installation/service start when already present.
- Never run `tailscale up` when `tailscale status --json` already reports `Running` with an IP.
- Targets that already have Nix + a connected Tailscale client are reported as `already_bootstrapped` with zero mutations.
- Auth keys live only on the controller (`~/.config/calnix-bootstrap/tailscale-auth-key` or env), never in firmware or git.

## Tests

```bash
cd controller && PYTHONPATH=. pytest -q
```

Firmware build:

```bash
cd firmware && nix shell nixpkgs#platformio -c pio run -e cyd
```
