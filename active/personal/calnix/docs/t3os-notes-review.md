# t3os notes review — what applies to calnix bootstrap / hosts / warden

Source: phone note `~/inbox/attachments/20261231-110844-T3os-Video-Notes.txt`
("I made a new thing" — Theo, t3.gg, 2026-12-31; https://youtu.be/5pQO2pXevQs).
t3os is an Ubuntu 26.04-based, agent-only OS image with preconfigured ssh/tailscale/
sudo/bash, kernel-panic auto-reboot, watchdog, no sleep, per-agent RAM caps, and a
"recovery USB + KVM" fleet story.

Audit date: 2026-12-31, against live hosts 1337book / thinker / dash / haswell and this repo.

## Rollout status (2026-12-31)

Implemented in the repo (megarepo calnix: `modules/agent.nix`, `modules/base.nix`,
`hosts/{1337book,thinker,dash,haswell}/configuration.nix`):

- `agent-<hostname>` account per host — bash shell, key-only ssh (mesh keys), linger,
  NOPASSWD sudo, extra groups (video/render/audio/input/dialout/networkmanager/warden),
  plus an `agent-run` wrapper that runs a command in a transient user scope capped at 8G
  (`AGENT_MEMORY_MAX` overrides).
- base hardening: `kernel.panic=10`, `kernel.panic_on_oops=1`, `softdog` module,
  `RuntimeWatchdogSec=1min`, `RebootWatchdogSec=10min`.
- servers (thinker/dash/haswell): logind ignore lid/suspend/idle, cpufreq `performance`.
- all hosts: warden `tailscale` check + auto-remediate interval 2 min (was 5).
- base packages: `sqlite`, `ffmpeg`, `imagemagick`.

State per host (verified with `~/calnix-rollout.sh verify <host>`):

| Host | Tree patched | Rebuilt | Verified |
|---|---|---|---|
| 1337book | `~/calnix` (via existing `warden-rebuild` helper) | yes, 2026-12-31 | all checks pass |
| dash | `/home/calvin/calnix` | pending (needs one `sudo nixos-rebuild switch`) | — |
| thinker | `/home/calvin/code/megarepo/active/personal/calnix` | pending | — |
| haswell | `/home/calvin/code/megarepo/active/personal/calnix` | pending | — |

Remaining rollout: `~/calnix-rollout.sh all` (asks for the sudo password on each remote host,
verifies, and stops on the first failure). After a host has its first rebuild its
`agent-<host>` login can rebuild it non-interactively:
`ssh agent-dash@dash 'sudo -n nixos-rebuild switch --flake /home/calvin/calnix#dash'`.

Still open (not part of this rollout): connectivity check beyond `tailscale` daemon state,
playwright install, and the haswell/thinker nixpkgs catch-up (kernel drift).

## TL;DR

Already aligned (no change): `/tmp` is on disk (not tmpfs) on all hosts; AppArmor is off
everywhere; per-service `MemoryMax` exists in Warden units; the tailnet self-heal check +
remediation exists on every host; the bootstrap image is network-first with a controller-held
key instead of baked secrets; Nix store handles the worktree/dedupe concerns.

Ten things worth doing — in rough priority order:

| # | Idea from t3os | Our state | Action |
|---|---|---|---|
| 1 | Bash for agents (fish/zsh caused 40–50% of agent tool errors) | `calvin` shell = `fish` on **all 4** hosts; our own probes today died on `lspci 2>/dev/null` and `/dev/nvidia*` globbing until we wrapped commands in `bash -s` | Add a dedicated `agent` user (bash + NOPASSWD sudo) or switch `calvin` to bash; keep fish only as an interactive opt-in |
| 2 | Auto-reboot after kernel panic | `kernel.panic = 0` on all 4 hosts (never reboots) | `boot.kernel.sysctl."kernel.panic" = 10` (+ `panic_on_oops=1`) in `modules/base.nix` |
| 3 | Hardware watchdog | `RuntimeWatchdogUSec = 0` everywhere; watchdogs exist on thinker (`iTCO_wdt`, `intel_oc_wdt`), dash (`SP5100 TCO`), haswell (`iTCO_wdt`, `iamt_wdt`, `intel_oc_wdt`), none exposed on 1337book | `systemd.settings.Manager.RuntimeWatchdogSec = "1min"` in `base.nix`; `boot.kernelModules = [ "softdog" ]` for 1337book |
| 4 | Disable sleep / lid close | No `services.logind` settings anywhere → default `HandleLidSwitch=suspend`. **thinker** (ThinkPad running the PXE/dnsmasq bootstrap server + Warden leaf + HomeCluster leaf) and **1337book** are laptops | `services.logind.settings.Login = { HandleLidSwitch = "ignore"; HandleLidSwitchExternalPower = "ignore"; IdleAction = "ignore"; }` for servers; at least external-power case for 1337book |
| 5 | Fixed CPU power governance (50 % perf loss) | thinker: `powersave` / `balance_performance` / `balanced` (always-on server); dash+haswell `schedutil`; 1337book `performance` via TLP | Set `powerManagement.cpufreqGovernor = "performance"` (or `schedutil` + `platform_profile=performance`) for thinker |
| 6 | Network self-heal every 2 min | Warden `tailscale` check + `remediate_tailscale` (restart daemon, then `tailscale up --auth-key`) runs every **5 min**; auto-remediate every 5 min; only checks daemon state, not route/DNS/link | Shorten to `*:0/2`; add a `connectivity` check (default route + DNS resolve) that remediates `nmcli device reconnect` / `NetworkManager` restart |
| 7 | Per-agent RAM caps | Caps exist for Warden units and k33p (512M–1G) but ad-hoc agent sessions run uncapped as `calvin` | Define `systemd.slices.agent` (`MemoryHigh`/`MemoryMax`) + an `agent-run` wrapper (`systemd-run --slice=agent.slice …`) |
| 8 | Preinstalled agent tools | `rg` + `gh` everywhere; `ffmpeg` + `magick` only on 1337book + thinker; `sqlite3` CLI **missing on all 4**; playwright missing everywhere | Add `sqlite`, `ffmpeg`, `imagemagick` to `base.nix`; gate `playwright-driver` + `chromium` behind an opt-in module (heavy) |
| 9 | Passwordless sudo for agents | `calvin` needs a password for sudo (`sudo -n true` fails); Warden user has scoped NOPASSWD (earlier "sudo: a terminal is required" failures → fixed with a setuid wrapper, `dcd6f731`); bootstrap image already sets `wheelNeedsPassword = false` | Give the new `agent` user NOPASSWD **only** on hosts treated as agent boxes; keep personal-data hosts scoped |
| 10 | Kernel chosen for Wi-Fi support | Kernel drift: 1337book + thinker on `7.0.10`, dash `6.18.57`, haswell `6.18.33` (dash's aic8800 USB Wi-Fi is out-of-tree) | Rebuild dash/haswell so the flake pin is uniform; keep the aic8800 module covered by a test |

## Bootstrap

What t3os does: an agent builds a **custom USB image** containing Wi‑Fi creds, SSH key,
GitHub auth, Claude/Codex config, and Tailscale preconfiguration, so the machine joins the
fleet on first boot. Also: a "recovery USB with SSH and Codex" and a KVM
(GL.iNet Comet / JetKVM) on every closet box.

What we do (`modules/bootstrap-*.nix`, `docs/bootstrap-installer-plan.md`): NixOS live ISO +
PXE proxyDHCP (on thinker) → `bootstrap` user with controller pubkey + NOPASSWD →
`bootstrapctl`/facts → controller drives `nixos-anywhere`/`disko`. Deliberately **no baked
secrets** ("No long-lived secrets baked into the image" in our own plan doc).

Applicable:

- **Tailscale auto-join is still a manual step** (`tailscale up --auth-key` over ssh).
  Add `calnix.bootstrap.connectivity.tailscaleAuthKeyFile` fed from a *single-use, ephemeral*
  key created per image build by the controller (our plan doc already lists "create one-time
  bootstrap credentials" as a controller responsibility). Keeps the no-secrets rule while
  removing the last interactive step.
- **Preload agent config the same way**: optional `calnix.bootstrap.agent.gitHubTokenFile` /
  agent dotfiles, again per-image one-offs, for GitHub auth and commit signing.
- **Recovery use case is undocumented**: the same ISO is a GRUB/kernel rescue disk (Theo's
  RTX 5090 stuck-at-GRUB story). Add a short "rescue an unbootable host with the bootstrap
  USB" section to `docs/bootstrap-installer-plan.md`; add `console=ttyS0` to
  `bootstrap-netboot` kernelParams for headless serial logs.
- **PXE single point of failure**: `modules/bootstrap-pxe.nix` runs only on thinker (a
  laptop whose lid-close still suspends, see #4). Either run proxyDHCP on a second host
  (1337book or dash) or accept USB as the fallback path.
- **Out-of-band**: no KVM/IPMI anywhere in the fleet; a ~$40–70 JetKVM-style dongle on
  haswell and thinker buys BIOS/GRUB-level recovery, which is exactly the failure t3os's
  origin story was about. Not a Nix change — a hardware note.

Not applicable / don't copy: Ubuntu+apt assumptions, XFS/partition layout for `/home`
(Nix store + GC already cover worktree churn), "wipe and dedicate the machine to agents"
(our hosts carry personal data; that is an argument for *not* enabling global NOPASSWD).

## Warden

Aligned already: per-unit `MemoryMax` (checks 256M, `wardend` 128M, backups 512M, autopilot
1G), `warden-auto-remediate` timer (5 min), `remediate_tailscale` (restart → re-auth with
stored key), peers/peer-health, plus more than t3os has (disk/temp/systemd/system-config
checks, dashboard, backups).

Gaps: see #6 (2-minute connectivity self-heal, route/DNS probe) and #7 (agent slice).
Also relevant to #1/#9: Warden runs as its own user with a narrow sudoers list; the
"sudo: a terminal is required" class of breakage we hit is exactly what a bash + NOPASSWD
`agent` user would remove for agent-driven work, without widening `warden` itself.

## Hosts

Covered above: #2 panic reboot, #3 watchdog, #4 sleep/lid, #5 governor, #8 tooling, #10
kernel drift. Already matching t3os: `/tmp` on disk on all hosts (not tmpfs),
AppArmor disabled (`/sys/module/apparmor/parameters/enabled = N` on all 4), NOPASSWD only
in the bootstrap image.

Nice-to-have from the virtual-display section: t3os runs XVNC + Openbox with one isolated
display per agent thread (up to 40, persisting 30 min). Our parallel UI work shares 1337book's
single Wayland session, so two agents driving the screen collide. If we start running
concurrent UI agents, a nested headless compositor per task (or `Xvnc` on demand) is the
cheap version of that idea — see `docs/ui-automation-demo.md`.

## Sketch of the base.nix change (items 2–4)

```nix
# modules/base.nix
boot.kernel.sysctl = {
  "kernel.panic" = 10;
  "kernel.panic_on_oops" = 1;
};

systemd.settings.Manager = {
  RuntimeWatchdogSec = "1min";
  RebootWatchdogSec = "10min";
};

# servers/closet hosts (thinker, dash, haswell) — not the daily-driver laptop
services.logind.settings.Login = {
  HandleLidSwitch = "ignore";
  HandleLidSwitchExternalPower = "ignore";
  IdleAction = "ignore";
};
```

Verify with: `cat /proc/sys/kernel/panic`, `systemctl show -p RuntimeWatchdogUSec`,
`cat /sys/class/watchdog/watchdog0/state` (should read `active` after the change).
