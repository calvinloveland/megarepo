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
    ../../modules/web-apps.nix
  ];

  # Hostname — old Haswell-era desktop repurposed as server
  networking.hostName = "haswell";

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

  # Resolve hostname to static LAN IP
  networking.hosts = {
    haswell = [ "192.168.1.168" ];
  };

  # Enable all firmware for broad hardware support
  hardware.enableAllFirmware = true;

  # Bootloader — systemd-boot for UEFI
  boot.loader.systemd-boot.enable = true;
  boot.loader.efi.canTouchEfiVariables = true;

  # Disable documentation to work around Python 3.12 doc build issue
  documentation.enable = false;
  documentation.man.enable = lib.mkForce false;
  documentation.doc.enable = false;
  documentation.info.enable = false;

  # Networking — NetworkManager manages both the onboard ethernet (eno1)
  # and the USB wifi adapter (wlp0s20u5). Wifi is the preferred link
  # (route-metric 50, autoconnect-priority 100); ethernet is a lower-priority
  # fallback (route-metric 500, autoconnect-priority 0). The connection
  # profiles live in NetworkManager's own storage rather than here because the
  # wifi profile contains the PSK, which must not be committed.
  networking.networkmanager.enable = true;
  networking.useDHCP = lib.mkDefault true;

  # Auto-mount the old HDD for file access
  services.udisks2.enable = true;
  services.devmon.enable = true;

  # Warden per-host monitoring agent
  calnix.warden = {
    enable = true;

    checks = {
      disk-usage = {
        enable = true;
        interval = "hourly";
        thresholds = { warn = 80; fail = 95; };
        exclude = [ "/boot" ];
      };
      memory = {
        enable = true;
        interval = "hourly";
        thresholds = { warn = 80; fail = 95; };
      };
      temperature = {
        enable = true;
        interval = "*:0/10";
        thresholds = { warn = 70; fail = 85; };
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
      cross-host-disks = {
        enable = false;
        interval = "*:0/15";
        thresholds = { warn = 80; fail = 90; };
        extraConfig = { migration_root = "/data/migrated"; };
      };
      system-config = {
        enable = true;
        interval = "daily";
        thresholds = { warn_days = 1; fail_days = 7; };
        # Needs read access to /home/calvin/calnix for flake change detection
        protectHome = "read-only";
      };
      # HomeCluster checks
      storage-report = {
        enable = true;
        interval = "hourly";
        thresholds = { warn = 85; fail = 95; };
      };
      object-store-health = {
        enable = true;
        interval = "hourly";
      };
    };

    # HomeCluster distributed storage
    homecluster = {
      enable = true;
      clusterRole = "both";  # Coordinator: report + aggregate
      objectStore.enable = true;
      storageOverrides = {
        "/data" = "hdd";
      };
      # Uncomment after creating the policy file:
      # placementPolicyFile = "/etc/warden/placement-policy.yaml";
    };

    # Auto-remediate failing checks
    autoRemediate = {
      enable = true;
      interval = "*:0/5";
    };

    # Pi integration — loads pi-warden extension automatically
    pi.enable = true;
    pi.autopilot.enable = true;
    pi.autopilot.model = "opencode-go/deepseek-v4.1-flash";

    # Peer API — enables other wardens to query this host
    peerApi.enable = true;

    # Web dashboard — aggregated view of all hosts
    dashboard.enable = true;

    # Backups — haswell is the backup server (has 8TB HDD at /data)
    backups = {
      enable = true;
      repositories = {
        local-data = {
          enable = true;
          type = "local";
          path = "/data/backups/warden/haswell";
          passwordFile = "/var/lib/warden/restic-password";
          schedule = "daily";
          paths = [
            "/home/calvin"
            "/etc/nixos"
            "/var/lib/calnix"
            "/var/lib/warden"
          ];
          exclude = [ "*.cache" "node_modules" ".venv" "__pycache__" "Downloads" "go" ".rustup" ".local/share/docker" "tmp-nix-store" ];  
        };
      };
    };

    # Known peers
    peers = {
      thinker = { host = "thinker"; enabled = true; };
      "1337book" = { host = "1337book"; enabled = true; };
      dash = { host = "dash"; enabled = true; };
    };
  };

  # k33p daemon — auto-commit and push watched paths every 5 minutes
  calnix.k33pDaemon.enable = true;

  # === Web Apps ===
  # Run select megarepo web apps as systemd services on this host
  calnix.webApps = {
    momos.enable = true;
    parambulator.enable = true;
    sub-day-generator.enable = true;
    code-reviewdle.enable = true;
    conway.enable = true;
    holdem.enable = false;
    tcg.enable = false;
    ops.enable = false;
  };

  # Root password for emergency console access (local only — SSH blocks root)
  users.users.root.hashedPassword = "";

  # Allow emergency shell if boot fails
  boot.initrd.systemd.emergencyAccess = true;

  # Create backup root directory for local and peer backups
  systemd.tmpfiles.rules = [
    "d /data/backups/warden 0775 warden warden - -"
    "d /data/backups/warden/haswell 0775 warden warden - -"
    "d /data/backups/warden/thinker 0775 warden warden - -"
    "d /data/backups/warden/1337book 0775 warden warden - -"
    "Z /data/backups/warden 0775 warden warden - -"
    "Z /data/backups/warden/haswell 0775 warden warden - -"
    "Z /data/backups/warden/thinker 0775 warden warden - -"
    "Z /data/backups/warden/1337book 0775 warden warden - -"
  ];
}
