{
  config,
  pkgs,
  lib,
  ...
}:
{
  # ThinkPad (Thinker) NixOS host configuration
  imports = [
    ./hardware-configuration.nix
    ../../modules/base.nix
    ../../modules/desktop.nix
    ../../modules/gaming.nix
    ../../homely-man.nix
    ../../python-dev.nix
    ../../modules/bootstrap-pxe.nix
  ];

  # PXE proxyDHCP/TFTP + controller HTTP server for automatic network bootstraps.
  calnix.bootstrapPxe = {
    enable = true;
    interface = "wlp0s20f3";
    serverAddress = "192.168.1.191";
  };
  networking.firewall.allowedTCPPorts = [ 8787 ];

  # Disable documentation to avoid Python 3.12 doc build issues
  documentation.enable = false;
  documentation.man.enable = lib.mkForce false;
  documentation.doc.enable = false;
  documentation.info.enable = false;

  hardware.enableAllFirmware = true;

  # Keep the small ThinkPad root filesystem from silently filling up.
  nix.gc = {
    automatic = true;
    dates = "weekly";
    options = "--delete-older-than 14d";
  };

  # Hostname
  networking.hostName = "thinker";

  # Dedicated agent account (bash, key-only ssh, NOPASSWD sudo).
  calnix.agent.enable = true;

  # Always-on server: never suspend on lid close / idle, and keep the CPU out of
  # powersave (see docs/t3os-notes-review.md #4, #5).
  services.logind.settings.Login = {
    HandleLidSwitch = "ignore";
    HandleLidSwitchExternalPower = "ignore";
    HandleLidSwitchDocked = "ignore";
    HandleSuspendKey = "ignore";
    HandleHibernateKey = "ignore";
    IdleAction = "ignore";
  };
  powerManagement.cpuFreqGovernor = "performance";

  # Ensure the hostname `thinker` resolves to the LAN IP 192.168.1.191
  networking.hosts = {
    thinker = [ "192.168.1.191" ];
  };

  # ThinkPad-specific options could go here (TLP, ACPI tweaks, etc.)

  # SSH — the shared remote-access module keeps the firewall closed so SSH is
  # Tailscale-only; thinker also needs LAN access for remote management.
  services.openssh.openFirewall = lib.mkForce true;

  # Warden per-host monitoring agent
  calnix.warden = {
    enable = true;

    checks = {
      disk-usage = {
        enable = true;
        interval = "hourly";
        thresholds = { warn = 80; fail = 95; };
      };
      memory = {
        enable = true;
        interval = "hourly";
        thresholds = { warn = 80; fail = 95; };
      };
      temperature = {
        enable = true;
        interval = "*:0/10";
        thresholds = { warn = 75; fail = 90; };
      };
      systemd-health = {
        enable = true;
        interval = "hourly";
      };
      peer-health = {
        enable = true;
        interval = "*:0/5";
      };
      tailscale = {
        enable = true;
        interval = "*:0/2";
      };
      system-config = {
        # Needs read access to the flake tree for change detection
        protectHome = "read-only";
        enable = true;
        interval = "daily";
        thresholds = { warn_days = 1; fail_days = 7; };
      };
    };

    autoRemediate = {
      enable = true;
      interval = "*:0/5";
    };
    pi.enable = true;
    pi.autopilot.enable = true;
    pi.autopilot.model = "opencode-go/deepseek-v4.1-flash";
    peerApi.enable = true;

    peers = {
      haswell = { host = "haswell"; enabled = true; };
      "1337book" = { host = "1337book"; enabled = true; };
      dash = { host = "dash"; enabled = true; };
    };

    # Backups — back up to haswell server via restic/SFTP
    backups = {
      enable = true;
      repositories = {
        haswell = {
          enable = true;
          type = "sftp";
          host = "haswell";
          path = "/data/backups/warden/thinker";
          schedule = "daily";
          paths = [
            "/home/calvin"
            "/etc/nixos"
            "/var/lib/calnix"
            "/var/lib/warden"
          ];
          exclude = [ "*.cache" "node_modules" ".venv" "__pycache__" "Downloads" "go" ".rustup" ];
        };
      };
    };

    # HomeCluster — leaf node
    homecluster = {
      enable = true;
      clusterRole = "leaf";
      objectStore.enable = true;
    };
  };
}
