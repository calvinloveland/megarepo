{
  config,
  pkgs,
  lib,
  ...
}:
{
  imports = [
    ./hardware-configuration.nix
    ../../modules/base.nix
    ../../modules/dash-status.nix
    ../../modules/aic8800.nix
  ];

  calnix.dashStatus.enable = true;
  calnix.aic8800.enable = true;

  documentation.enable = false;
  documentation.man.enable = lib.mkForce false;
  documentation.doc.enable = false;
  documentation.info.enable = false;

  hardware.enableAllFirmware = true;

  networking.hostName = "dash";

  # Dedicated agent account (bash, key-only ssh, NOPASSWD sudo).
  calnix.agent.enable = true;

  # Always-on server: never suspend on idle, keep the CPU out of powersave
  # (see docs/t3os-notes-review.md #4, #5).
  services.logind.settings.Login = {
    HandleLidSwitch = "ignore";
    HandleLidSwitchExternalPower = "ignore";
    HandleLidSwitchDocked = "ignore";
    HandleSuspendKey = "ignore";
    HandleHibernateKey = "ignore";
    IdleAction = "ignore";
  };
  powerManagement.cpuFreqGovernor = "performance";
  networking.networkmanager.enable = true;

  environment.systemPackages = with pkgs; [ iw usbutils ];
  networking.hosts = {
    dash = [ "192.168.1.201" ];
  };

  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;

  zramSwap.enable = true;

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

    autoRemediate.enable = true;
    autoRemediate.interval = "*:0/5";
    pi.enable = true;
    pi.autopilot.enable = true;
    pi.autopilot.model = "opencode-go/deepseek-v4.1-flash";
    peerApi.enable = true;

    peers = {
      haswell = { host = "haswell"; enabled = true; };
      "1337book" = { host = "1337book"; enabled = true; };
      thinker = { host = "thinker"; enabled = true; };
    };

    backups = {
      enable = true;
      repositories = {
        haswell = {
          enable = true;
          type = "sftp";
          host = "haswell";
          path = "/data/backups/warden/dash";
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

    homecluster = {
      enable = true;
      clusterRole = "leaf";
      objectStore.enable = true;
    };
  };
}
