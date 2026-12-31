{
  config,
  pkgs,
  lib,
  ...
}:
let
  cfg = config.calnix.warden;

  # Source tree: all Warden Python scripts
  wardenSource = pkgs.runCommand "warden-source" { } ''
    mkdir -p "$out"
    cp -r ${./.}/*.py "$out/"
    mkdir -p "$out/checks"
    cp ${./.}/checks/*.py "$out/checks/"
    if [ -d ${./.}/homecluster ]; then
      mkdir -p "$out/homecluster"
      cp ${./.}/homecluster/*.py "$out/homecluster/"
    fi
    if [ -d ${./.}/dashboard ]; then
      mkdir -p "$out/dashboard"
      cp -r ${./.}/dashboard/*.py "$out/dashboard/"
    fi
  '';

  # wardenctl CLI entry point
  wardenctl = pkgs.writeShellApplication {
    name = "wardenctl";
    runtimeInputs = with pkgs; [
      python3
      lm_sensors
      coreutils
      gnugrep
      systemd
      tailscale
    ];
    text = ''
      export WARDEN_STATE_DIR=${cfg.stateDir}
      exec ${pkgs.python3}/bin/python3 ${wardenSource}/wardenctl.py "$@"
    '';
  };

  # Convert simple interval strings to systemd OnCalendar format.
  # Supports: "10min", "30min", "hourly", "daily", "weekly", "monthly",
  # or pass through any string that already looks like a calendar spec.
  toOnCalendar = interval:
    let
      known = {
        minutely = "*:0/1";
        hourly = "hourly";
        daily = "daily";
        weekly = "weekly";
        monthly = "monthly";
      };
      matchMin = builtins.match "([0-9]+)min" interval;
    in
    if builtins.hasAttr interval known then known.${interval}
    else if matchMin != null then "*:0/" + (builtins.elemAt matchMin 0)
    else interval;

  # Check runner (used by systemd timer)
  runChecks = pkgs.writeShellScript "warden-run-checks" ''
    export WARDEN_STATE_DIR=${cfg.stateDir}
    # Check services run with a minimal systemd PATH; expose lm_sensors here so
    # the temperature check can actually find `sensors`.
    export PATH=${pkgs.lm_sensors}/bin:${pkgs.python3}/bin:$PATH
    exec ${pkgs.python3}/bin/python3 ${wardenSource}/runner.py "$@"
  '';

  # Format state dir as tmpfiles rules
  stateDirs = [
    "d ${cfg.stateDir} 0775 warden warden - -"
    "d ${cfg.stateDir}/checks 0775 warden warden - -"
    "d ${cfg.stateDir}/peers 0775 warden warden - -"
    "d ${cfg.stateDir}/homecluster 0775 warden warden - -"
  ]
  ++ lib.optionals cfg.pi.enable [
    "d ${cfg.stateDir}/.pi 2770 warden warden - -"
    "d ${cfg.stateDir}/.pi/agent 2770 warden warden - -"
  ]
  # HomeCluster object store directory
  ++ lib.optionals cfg.homecluster.enable [
    "d ${cfg.homecluster.objectStore.root} 0775 warden warden - -"
    "d ${cfg.homecluster.objectStore.root}/objects 0775 warden warden - -"
    "d ${cfg.homecluster.objectStore.root}/metadata 0775 warden warden - -"
    "d ${cfg.homecluster.objectStore.root}/staging 0775 warden warden - -"
    "Z ${cfg.homecluster.objectStore.root} 0775 warden warden - -"
  ]
  # HomeCluster metadata database directory (parent role)
  ++ lib.optionals (cfg.homecluster.enable && (cfg.homecluster.clusterRole == "parent" || cfg.homecluster.clusterRole == "both")) [
    "d ${builtins.dirOf cfg.homecluster.metadataDb} 0775 warden warden - -"
  ];

  # Build the check timer list
  enabledChecks = lib.filterAttrs (name: checkCfg: checkCfg.enable) cfg.checks;

  # Helper to convert check name to a systemd-safe name
  sanitizeName = name: builtins.replaceStrings ["-"] ["_"] name;

in
{
  options.calnix.warden = {
    enable = lib.mkEnableOption "Warden per-host monitoring agent";

    stateDir = lib.mkOption {
      type = lib.types.str;
      default = "/var/lib/warden";
      description = "Warden state directory";
    };

    checks = lib.mkOption {
      description = "Health check configuration";
      default = { };
      type = lib.types.attrsOf (lib.types.submodule ({
        options = {
          enable = lib.mkEnableOption "this health check";
          interval = lib.mkOption {
            type = lib.types.str;
            default = "10min";
            description = "How often to run this check (systemd timer format)";
          };
          thresholds = lib.mkOption {
            type = lib.types.attrsOf lib.types.ints.unsigned;
            default = { };
            description = "Check-specific thresholds (e.g., warn=80, fail=95)";
          };
          exclude = lib.mkOption {
            type = lib.types.listOf lib.types.str;
            default = [ ];
            description = "Check-specific exclusions (e.g., filesystem paths)";
          };
          protectHome = lib.mkOption {
            type = lib.types.either lib.types.bool lib.types.str;
            default = true;
            description = "ProtectHome setting for this check's systemd service (true, false, 'read-only', 'tmpfs')";
          };
          extraConfig = lib.mkOption {
            type = lib.types.attrsOf lib.types.anything;
            default = { };
            description = "Additional check-specific configuration";
          };
        };
      }));
    };

    backups = {
      enable = lib.mkEnableOption "Warden backup management";

      tool = lib.mkOption {
        type = lib.types.str;
        default = "restic";
        description = "Backup tool to use (restic currently supported)";
      };

      repositories = lib.mkOption {
        type = lib.types.attrsOf (lib.types.submodule ({
          options = {
            type = lib.mkOption {
              type = lib.types.enum [ "local" "sftp" "rest" ];
              default = "local";
              description = "Repository type";
            };
            path = lib.mkOption {
              type = lib.types.str;
              description = "Repository path (local path or remote path for sftp)";
            };
            host = lib.mkOption {
              type = lib.types.nullOr lib.types.str;
              default = null;
              description = "SFTP host (for type=sftp)";
            };
            passwordFile = lib.mkOption {
              type = lib.types.nullOr lib.types.str;
              default = null;
              description = "Path to restic password file";
            };
            schedule = lib.mkOption {
              type = lib.types.str;
              default = "daily";
              description = "Backup schedule (systemd OnCalendar format)";
            };
            retention = lib.mkOption {
              type = lib.types.attrsOf lib.types.ints.unsigned;
              default = { keep-daily = 7; keep-weekly = 4; keep-monthly = 6; };
              description = "Restic retention policy";
            };
            paths = lib.mkOption {
              type = lib.types.listOf lib.types.str;
              default = [ ];
              description = "Paths to back up";
            };
            exclude = lib.mkOption {
              type = lib.types.listOf lib.types.str;
              default = [ "*.cache" "node_modules" ".venv" "__pycache__" ];
              description = "Exclude patterns";
            };
            timeout = lib.mkOption {
              type = lib.types.ints.unsigned;
              default = 7200;
              description = "Backup timeout in seconds";
            };
            enable = lib.mkEnableOption "this backup repository";
          };
        }));
        default = { };
        description = "Backup repository configurations";
      };

      preHook = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        description = "Shell command to run before backups (e.g., database dump)";
      };

      postHook = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        description = "Shell command to run after backups";
      };
    };

    peerApi = {
      enable = lib.mkEnableOption "Warden HTTP API daemon (wardend) for peer communication";
      port = lib.mkOption {
        type = lib.types.port;
        default = 9090;
        description = "Port for the Warden HTTP API";
      };
    };

    homecluster = {
      enable = lib.mkEnableOption "HomeCluster distributed storage integration";

      objectStore = {
        enable = lib.mkEnableOption "local content-addressed object store";

        root = lib.mkOption {
          type = lib.types.str;
          default = "/var/lib/homecluster/objects";
          description = "Root directory for the content-addressed object store";
        };
      };

      clusterRole = lib.mkOption {
        type = lib.types.enum [ "leaf" "parent" "both" ];
        default = "leaf";
        description = ''
          HomeCluster role for this node.
          - leaf: Reports storage to parent, serves object requests.
          - parent: Aggregates cluster metadata, runs placement scheduler.
          - both: Acts as both leaf and parent (typical for a desktop/NAS).
        '';
      };

      metadataDb = lib.mkOption {
        type = lib.types.str;
        default = "/var/lib/homecluster/metadata.db";
        description = "Path to the SQLite database for cluster metadata (parent role only)";
      };

      storageOverrides = lib.mkOption {
        type = lib.types.attrsOf lib.types.str;
        default = { };
        example = {
          "/mnt/hdd" = "hdd";
          "/mnt/cold" = "archive";
        };
        description = "Override storage class detection for specific mount points";
      };

      placementPolicyFile = lib.mkOption {
        type = lib.types.nullOr lib.types.str;
        default = null;
        example = "/etc/warden/placement-policy.yaml";
        description = "Path to YAML placement policy file with rules";
      };

      fuseMount = {
        enable = lib.mkEnableOption "HomeCluster FUSE mount (/homecluster namespace)";

        mountPoint = lib.mkOption {
          type = lib.types.str;
          default = "/homecluster";
          description = "Mount point for the unified namespace";
        };

        readonly = lib.mkOption {
          type = lib.types.bool;
          default = false;
          description = "Mount the filesystem as read-only";
        };
      };
    };

    peers = lib.mkOption {
      type = lib.types.attrsOf (lib.types.submodule ({
        options = {
          host = lib.mkOption {
            type = lib.types.str;
            description = "Tailscale hostname or IP of peer Warden";
          };
          port = lib.mkOption {
            type = lib.types.port;
            default = 9090;
            description = "Warden HTTP API port";
          };
          enabled = lib.mkEnableOption "this peer connection";
        };
      }));
      default = { };
      description = "Peer Warden hosts for inter-warden communication";
    };

    autoRemediate = {
      enable = lib.mkEnableOption "auto-remediation of failing checks";
      interval = lib.mkOption {
        type = lib.types.str;
        default = "hourly";
        description = "How often to run auto-remediation (OnCalendar format)";
      };
    };

    dashboard = {
      enable = lib.mkEnableOption "Warden web dashboard (Flask UI showing all hosts)";
      port = lib.mkOption {
        type = lib.types.port;
        default = 9091;
        description = "Port for the dashboard web UI";
      };
    };

    pi = {
      enable = lib.mkEnableOption "Pi integration (load Warden extension into Pi)";

      autopilot = {
        enable = lib.mkEnableOption "persistent Pi autopilot Warden session";

        model = lib.mkOption {
          type = lib.types.str;
          default = "opencode-go/deepseek-v4.1-flash";
          description = "Model to use for the autopilot Warden agent";
        };

        interval = lib.mkOption {
          type = lib.types.str;
          default = "*:0/30";
          description = "How often the autopilot checks and remediates (systemd OnCalendar format)";
        };
      };
    };
  };

  config = lib.mkIf cfg.enable {
    # Dedicated warden system user with passwordless sudo
    users.groups.warden = { };
    users.users.warden = {
      isSystemUser = true;
      group = "warden";
      extraGroups = [ "users" ];
      description = "Warden per-host monitoring agent";
      home = cfg.stateDir;
      createHome = false;
      shell = pkgs.bash;
    };
    users.users.calvin.extraGroups = [ "warden" ];

    # Peer Warden API + status reports travel over LAN/Tailscale on the peer
    # API port. wardend binds 0.0.0.0 so it is reachable even when the
    # Tailscale IP is not assigned yet at boot.
    networking.firewall = lib.mkIf cfg.peerApi.enable {
      allowedTCPPorts = [ cfg.peerApi.port ];
      interfaces.tailscale0.allowedTCPPorts = [ cfg.peerApi.port ];
    };

    # Warden user gets passwordless sudo for system operations
    security.sudo.extraRules = [{
      users = [ "warden" ];
      commands = [{
        command = "ALL";
        options = [ "NOPASSWD" ];
      }];
    }];
    security.sudo.extraConfig = ''
      Defaults:warden !requiretty
    '';

    # State directory + Pi extension symlink
    systemd.tmpfiles.rules = stateDirs
      ++ lib.optionals cfg.pi.enable [
        "L+ /home/calvin/.pi/agent/extensions/pi-warden.ts - - - - ${./../../pi-packages/pi-warden/extensions/warden.ts}"
      ];



    # Systemd services: check services + identity init + optional gen recording + wardend daemon
    systemd.services =
      let
        checkServices = lib.mapAttrs' (checkName: checkCfg: {
          name = "warden-check-${sanitizeName checkName}";
          value = {
            description = "Warden check: ${checkName}";
            after = [ "network.target" ];
            environment = {
              WARDEN_AUTO_REMEDIATE = "0";
            };
            serviceConfig = {
              Type = "oneshot";
              ExecStart = "${runChecks} --exit-zero --check ${checkName}";
              User = "warden";
              Group = "warden";
              NoNewPrivileges = true;
              ProtectSystem = "strict";
              ProtectHome = checkCfg.protectHome;
              PrivateTmp = true;
              ProtectProc = "default";
              ReadWritePaths = [ cfg.stateDir ];
              MemoryMax = "256M";
              TimeoutStartSec = "30";
            };
          };
        }) enabledChecks;

        wardenInit = {
          warden-init = {
            description = "Initialize Warden identity and state";
            wantedBy = [ "multi-user.target" ];
            before = lib.mapAttrsToList (name: _: "warden-check-${sanitizeName name}.service") enabledChecks;
            serviceConfig = {
              Type = "oneshot";
              RemainAfterExit = true;
              ExecStart = "${wardenctl}/bin/wardenctl identify";
              User = "warden";
              Group = "warden";
              ReadWritePaths = [ cfg.stateDir ];
              StandardOutput = "null";
              StandardError = "journal";
            };
          };
        };

        recordGeneration = lib.optionalAttrs (config ? calnix && config.calnix ? stateDir) {
          warden-record-generation = let
            recordGenPy = pkgs.writeText "warden-record-generation.py" ''
              import json, os
              wd = os.environ.get("WARDEN_STATE_DIR", "/var/lib/warden")
              state_file = os.path.join(wd, "state.json")
              gen = os.environ.get("NIXOS_GENERATION", "unknown")
              if os.path.exists(state_file):
                  with open(state_file) as f:
                      state = json.load(f)
                  state.setdefault("generation", {})
                  state["generation"]["current"] = gen
                  state["generation"]["last_rebuild"] = {
                      "result": "success",
                      "timestamp": os.popen("date -Iseconds").read().strip(),
                  }
                  with open(state_file, "w") as f:
                      json.dump(state, f, indent=2, sort_keys=True)
            '';
            recordGenSh = pkgs.writeShellScript "warden-record-gen" ''
              export WARDEN_STATE_DIR=${cfg.stateDir}
              GEN=$(nixos-version --json 2>/dev/null | ${pkgs.jq}/bin/jq -r '.configurationRevision // "unknown"' || echo "unknown")
              export NIXOS_GENERATION="$GEN"
              exec ${pkgs.python3}/bin/python3 ${recordGenPy}
            '';
          in {
            description = "Record NixOS generation in Warden state";
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "oneshot";
              RemainAfterExit = true;
              ExecStart = recordGenSh;
              User = "warden";
              Group = "warden";
              ReadWritePaths = [ cfg.stateDir config.calnix.stateDir ];
            };
          };
        };

        wardend = lib.optionalAttrs cfg.peerApi.enable {
          wardend = {
            description = "Warden HTTP API daemon for inter-warden communication";
            after = [ "network.target" "tailscaled.service" ];
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "simple";
              ExecStart = ''${pkgs.python3}/bin/python3 ${wardenSource}/wardend.py --port ${toString cfg.peerApi.port} --bind 0.0.0.0'';
              # Ensure sudo + tailscale are in PATH for Tailscale IP detection
              Environment = [
                "PATH=/run/wrappers/bin:/run/current-system/sw/bin"
                "WARDEN_BIND=0.0.0.0"
              ];
              User = "warden";
              Group = "warden";
              Restart = "on-failure";
              RestartSec = "10";
              ReadWritePaths = [ cfg.stateDir ];
              ProtectProc = "default";
              PrivateTmp = true;
              MemoryMax = "128M";
              TimeoutStartSec = "30";
            };
          };
        };
        backupServices = lib.optionalAttrs cfg.backups.enable (
          lib.mapAttrs' (repoName: repoCfg: {
            name = "warden-backup-${sanitizeName repoName}";
            value = {
              description = "Warden backup: ${repoName}";
              after = [ "network.target" ];
              serviceConfig = {
                Type = "oneshot";
                ExecStart = ''${pkgs.python3}/bin/python3 ${wardenSource}/backup_runner.py run --repository ${repoName}'';
                User = "warden";
                Group = "warden";
                ReadWritePaths = [ cfg.stateDir ] ++ repoCfg.paths;
                MemoryMax = "512M";
                TimeoutStartSec = "${toString repoCfg.timeout}";
              };
            };
          }) (lib.filterAttrs (n: r: r.enable) cfg.backups.repositories)
        );

        backupCheckServices = lib.optionalAttrs cfg.backups.enable (
          lib.mapAttrs' (repoName: repoCfg: {
            name = "warden-backup-check-${sanitizeName repoName}";
            value = {
              description = "Warden backup integrity check: ${repoName}";
              after = [ "network.target" ];
              serviceConfig = {
                Type = "oneshot";
                ExecStart = ''${pkgs.python3}/bin/python3 ${wardenSource}/backup_runner.py check --repository ${repoName}'';
                User = "warden";
                Group = "warden";
                ReadWritePaths = [ cfg.stateDir ];
                MemoryMax = "512M";
                TimeoutStartSec = "7200";
              };
            };
          }) (lib.filterAttrs (n: r: r.enable) cfg.backups.repositories)
        );

        wardenReportService = lib.optionalAttrs cfg.enable {
          warden-report = {
            description = "Report Warden health status to all configured peers";
            after = [ "network.target" "wardend.service" ];
            serviceConfig = {
              Type = "oneshot";
              ExecStart = ''${pkgs.python3}/bin/python3 ${wardenSource}/warden_report.py'';
              User = "warden";
              Group = "warden";
              Environment = [ "PATH=/run/wrappers/bin:/run/current-system/sw/bin" ];
              ReadWritePaths = [ cfg.stateDir ];
              MemoryMax = "128M";
              TimeoutStartSec = "60";
            };
          };
        };

        wardenPiPerms = lib.optionalAttrs cfg.pi.enable {
          warden-pi-perms = {
            description = "Secure Warden Pi config directory permissions";
            after = [ "systemd-tmpfiles-resetup.service" ];
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "oneshot";
              ExecStart = pkgs.writeShellScript "warden-pi-perms" ''
                set -e
                ${pkgs.coreutils}/bin/install -d -o warden -g warden -m 2770 ${cfg.stateDir}/.pi ${cfg.stateDir}/.pi/agent
                for f in auth.json settings.json; do
                  if [ -e "${cfg.stateDir}/.pi/agent/$f" ]; then
                    ${pkgs.coreutils}/bin/chown warden:warden "${cfg.stateDir}/.pi/agent/$f"
                    ${pkgs.coreutils}/bin/chmod 660 "${cfg.stateDir}/.pi/agent/$f"
                  fi
                done
              '';
              User = "root";
              Group = "root";
            };
          };
        };

        autoRemediateService = lib.optionalAttrs cfg.autoRemediate.enable {
          "warden-auto-remediate" = {
            description = "Auto-remediate failing Warden checks";
            after = [ "network.target" ];
            serviceConfig = {
              Type = "oneshot";
              ExecStart = ''${pkgs.python3}/bin/python3 ${wardenSource}/remediation.py run-all'';
              User = "warden";
              Group = "warden";
              Environment = [ "PATH=/run/wrappers/bin:/run/current-system/sw/bin" ];
              ReadWritePaths = [ cfg.stateDir ];
              MemoryMax = "256M";
              TimeoutStartSec = "300";
            };
          };
        };

        # Service: rebuild NixOS system (invoked by Warden remediation)
        wardenRebuild = lib.optionalAttrs cfg.enable {
          warden-rebuild = {
            description = "Rebuild NixOS system configuration from flake";
            after = [ "network.target" ];
            serviceConfig = {
              Type = "oneshot";
              ExecStart = pkgs.writeShellScript "warden-rebuild" ''
                set -euo pipefail
                host="${config.networking.hostName}"
                for flake_dir in \
                  /home/calvin/code/megarepo/active/personal/calnix \
                  /home/calvin/megarepo/active/personal/calnix \
                  /home/calvin/calnix
                do
                  if /run/wrappers/bin/sudo ${pkgs.coreutils}/bin/test -e "$flake_dir/flake.nix"; then
                    exec /run/wrappers/bin/sudo ${pkgs.nixos-rebuild}/bin/nixos-rebuild switch --flake "$flake_dir#$host"
                  fi
                done
                echo "warden-rebuild: no calnix flake path found" >&2
                exit 1
              '';
              User = "warden";
              Group = "warden";
              MemoryMax = "2G";
              TimeoutStartSec = "600";
              StandardOutput = "journal";
              StandardError = "journal";
            };
          };
        };
        dashboardApp = lib.optionalAttrs cfg.dashboard.enable (let
          pythonWithFlask = pkgs.python3.withPackages (ps: [ ps.flask ]);
        in {
          warden-dashboard = {
            description = "Warden web dashboard (Flask)";
            after = [ "network.target" ];
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "simple";
              ExecStart = ''${pythonWithFlask}/bin/python3 ${wardenSource}/dashboard/app.py --port ${toString cfg.dashboard.port}'';
              User = "warden";
              Group = "warden";
              Restart = "on-failure";
              RestartSec = "10";
              ReadWritePaths = [ cfg.stateDir ];
              ProtectProc = "default";
              PrivateTmp = true;
              MemoryMax = "256M";
              TimeoutStartSec = "30";
            };
          };
        });

        fuseMountService = lib.optionalAttrs (cfg.homecluster.enable && cfg.homecluster.fuseMount.enable) (let
          pythonWithFuse = pkgs.python3.withPackages (ps: [ ps.fusepy ]);
        in {
          homecluster-fuse = {
            description = "HomeCluster FUSE mount — unified /homecluster namespace";
            after = [ "network.target" "warden-init.service" ];
            wants = [ "warden-init.service" ];
            wantedBy = [ "multi-user.target" ];
            environment = {
              HOME_CLUSTER_STORE = cfg.homecluster.objectStore.root;
              HOME_CLUSTER_METADB = cfg.homecluster.metadataDb;
              WARDEN_STATE_DIR = cfg.stateDir;
            };
            serviceConfig = {
              Type = "simple";
              ExecStart = ''${pythonWithFuse}/bin/python3 ${wardenSource}/homecluster/fuse_mount.py ${cfg.homecluster.fuseMount.mountPoint} --foreground'';
              ExecStop = ''${pkgs.fuse3}/bin/fusermount3 -u ${cfg.homecluster.fuseMount.mountPoint} 2>/dev/null || true'';
              ExecStopPost = ''${pkgs.fuse3}/bin/fusermount3 -u ${cfg.homecluster.fuseMount.mountPoint} 2>/dev/null || true'';
              User = "warden";
              Group = "warden";
              Restart = "on-failure";
              RestartSec = "5";
              ReadWritePaths = [
                cfg.stateDir
                cfg.homecluster.fuseMount.mountPoint
                cfg.homecluster.objectStore.root
              ];
              DeviceAllow = "/dev/fuse";
              AmbientCapabilities = "";
              CapabilityBoundingSet = "";
              PrivateTmp = true;
              MemoryMax = "256M";
              TimeoutStartSec = "30";
              TimeoutStopSec = "10";
            };
          };
        });

        dashboardServices = {
          warden-banner = {
            description = "Show Warden health status on console";
            after = [ "network.target" ];
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "oneshot";
              RemainAfterExit = true;
              ExecStart = ''${pkgs.bash}/bin/bash ${./warden-banner.sh} > /dev/tty1 2>/dev/null || true'';
              StandardOutput = "null";
              StandardError = "journal+console";
            };
          };
          warden-motd = {
            description = "Update MOTD with Warden status";
            after = [ "warden-init.service" ];
            wantedBy = [ "multi-user.target" ];
            serviceConfig = {
              Type = "oneshot";
              RemainAfterExit = true;
              ExecStart = ''${pkgs.bash}/bin/bash ${./warden-banner.sh} > /run/warden-motd 2>/dev/null || true'';
              StandardOutput = "null";
            };
          };
        };

        autopilotService = lib.optionalAttrs (cfg.pi.enable && cfg.pi.autopilot.enable) {
          warden-pi-autopilot = {
            description = "Warden Pi autopilot agent";
            after = [ "network.target" "warden-init.service" ];
            serviceConfig = let
              wardenSystemPrompt = pkgs.writeText "warden-autopilot-prompt.md" ''
                You are the Warden — an autonomous per-host agent for the host **${config.networking.hostName}**.
                You are running via Pi on model **opencode-go/deepseek-v4.1-flash**. Use this AI reasoning to debug complex issues that regular health checks, deterministic code, or automatic remediation cannot solve.

                In each scheduled run:
                1. Call warden_run_checks once (or warden_status if checks are fresh).
                2. Treat every check with status `pass` OR `warn` as informational only. Warnings (disk >80%, no temperature sensors, peer-health unreachable, cross-host-disks) are NOT failures and must NOT be investigated. Do NOT explore the filesystem, ports, disks, source code, or backups for warnings.
                3. If no check has status `fail`, immediately call the complete tool with a one-line status. Do not run any other commands.
                4. Only when a check has status `fail`: inspect that failing check, use warden_remediate where appropriate, or apply a minimal safe fix with bash/sudo, then re-run the failing check.
                5. Never run destructive actions (backup runs, garbage collection, pruning, reboots) unless explicitly required by a failing check.
                6. Avoid broad filesystem scans, long `du`/`find`/`grep` runs, and probing unrelated hosts/ports. Keep the run short.
                7. If an issue cannot be solved safely, explain the diagnosis in your final message and call complete.

                Always call the complete tool at the end of the run.
              '';
              autopilotCmd = pkgs.writeShellScript "warden-pi-autopilot" ''
                set -euo pipefail
                autopilotExtDir="$(mktemp -d)"
                trap "rm -rf $autopilotExtDir" EXIT
                cp ${./../../pi-packages/pi-autopilot-complete/extensions/autopilot-complete.ts} "$autopilotExtDir/autopilot-complete.ts"
                cp ${./../../pi-packages/pi-autopilot-complete/extensions/autopilot-mode-state.mjs} "$autopilotExtDir/autopilot-mode-state.mjs"
                exec ${pkgs.pi-agent-harness}/bin/pi -p \
                  --no-extensions \
                  -e "$autopilotExtDir/autopilot-complete.ts" \
                  -e ${./../../pi-packages/pi-warden/extensions/warden.ts} \
                  --system-prompt ${wardenSystemPrompt} \
                  --model ${cfg.pi.autopilot.model} \
                  "Run all health checks, remediate any issues, and report status. Then call complete."
              '';
            in {
              Type = "oneshot";
              ExecStart = autopilotCmd;
              User = "warden";
              Group = "warden";
              WorkingDirectory = cfg.stateDir;
              Environment = [
                "HOME=${cfg.stateDir}"
                "PI_CODING_AGENT_DIR=${cfg.stateDir}/.pi/agent"
                "PATH=/run/current-system/sw/bin:/run/wrappers/bin"
              ];
              ReadWritePaths = [ cfg.stateDir ];
              TimeoutStartSec = "300";
              MemoryMax = "2G";
              StandardOutput = "journal+console";
              StandardError = "journal";
            };
          };
        };
      in
        checkServices // wardenInit // recordGeneration // wardend
        // backupServices // backupCheckServices // autoRemediateService
        // wardenReportService // wardenPiPerms
        // wardenRebuild
        // dashboardServices // dashboardApp // fuseMountService // autopilotService;

    # Timers for each check
    systemd.timers =
      let
        checkTimers = lib.mapAttrs' (checkName: checkCfg: {
          name = "warden-check-${sanitizeName checkName}";
          value = {
            description = "Timer for Warden check: ${checkName}";
            wantedBy = [ "timers.target" ];
            timerConfig = {
              OnCalendar = toOnCalendar checkCfg.interval;
              Persistent = true;
              RandomizedDelaySec = "60";
            };
          };
        }) enabledChecks;

        backupTimers = lib.optionalAttrs cfg.backups.enable (
          lib.mapAttrs' (repoName: repoCfg: {
            name = "warden-backup-${sanitizeName repoName}";
            value = {
              description = "Timer for Warden backup: ${repoName}";
              wantedBy = [ "timers.target" ];
              timerConfig = {
                OnCalendar = repoCfg.schedule;
                Persistent = true;
                RandomizedDelaySec = "300";
              };
            };
          }) (lib.filterAttrs (n: r: r.enable) cfg.backups.repositories)
        );

        backupCheckTimers = lib.optionalAttrs cfg.backups.enable (
          lib.mapAttrs' (repoName: repoCfg: {
            name = "warden-backup-check-${sanitizeName repoName}";
            value = {
              description = "Weekly integrity check: ${repoName}";
              wantedBy = [ "timers.target" ];
              timerConfig = {
                OnCalendar = "weekly";
                Persistent = true;
                RandomizedDelaySec = "600";
              };
            };
          }) (lib.filterAttrs (n: r: r.enable) cfg.backups.repositories)
        );
        wardenReportTimer = lib.optionalAttrs cfg.enable {
          warden-report = {
            description = "Periodic Warden peer status report";
            wantedBy = [ "timers.target" ];
            timerConfig = {
              OnCalendar = "minutely";
              Persistent = true;
              RandomizedDelaySec = "15";
            };
          };
        };
        autoRemediateTimer = lib.optionalAttrs cfg.autoRemediate.enable {
          "warden-auto-remediate" = {
            description = "Auto-remediate failing Warden checks";
            wantedBy = [ "timers.target" ];
            timerConfig = {
              OnCalendar = cfg.autoRemediate.interval;
              Persistent = true;
              RandomizedDelaySec = "120";
            };
          };
        };
        autopilotTimer = lib.optionalAttrs (cfg.pi.enable && cfg.pi.autopilot.enable) {
          "warden-pi-autopilot" = {
            description = "Periodic Warden Pi autopilot run";
            wantedBy = [ "timers.target" ];
            timerConfig = {
              OnCalendar = cfg.pi.autopilot.interval;
              Persistent = false;
              RandomizedDelaySec = "60";
            };
          };
        };
      in
        checkTimers // backupTimers // backupCheckTimers // wardenReportTimer // autoRemediateTimer // autopilotTimer;

    # Generate warden config JSON with thresholds + peers + backups
    environment.etc."warden/config.json".source = let
      checksConfig = lib.mapAttrs (name: checkCfg: {
        inherit (checkCfg) thresholds exclude;
      } // checkCfg.extraConfig) enabledChecks;

      peersConfig = lib.mapAttrs (name: peerCfg: {
        inherit (peerCfg) host port;
      }) (lib.filterAttrs (name: peerCfg: peerCfg.enabled) cfg.peers);

      backupsConfig = lib.optionalAttrs cfg.backups.enable {
        tool = cfg.backups.tool;
        preHook = cfg.backups.preHook;
        postHook = cfg.backups.postHook;
        repositories = lib.mapAttrs (name: repo: {
          inherit (repo) type path host passwordFile schedule timeout paths exclude;
          retention = repo.retention;
        }) (lib.filterAttrs (n: r: r.enable) cfg.backups.repositories);
      };

      homeclusterConfig = lib.optionalAttrs cfg.homecluster.enable {
        homecluster = {
          enable = true;
          clusterRole = cfg.homecluster.clusterRole;
          objectStoreRoot = cfg.homecluster.objectStore.root;
          metadataDb = cfg.homecluster.metadataDb;
          storageOverrides = cfg.homecluster.storageOverrides;
          placementPolicyFile = cfg.homecluster.placementPolicyFile;
          fuseMount = {
            enable = cfg.homecluster.fuseMount.enable;
            mountPoint = cfg.homecluster.fuseMount.mountPoint;
            readonly = cfg.homecluster.fuseMount.readonly;
          };
        };
      };

      allConfig = {
        checks = checksConfig;
        peers = peersConfig;
      } // (if cfg.backups.enable then { backups = backupsConfig; } else {})
        // homeclusterConfig;
    in
      pkgs.writeText "warden-config.json" (builtins.toJSON allConfig);

    # ── Login banner ───────────────────────────────────────────

    environment.etc."warden/banner.sh".source = ./warden-banner.sh;

    # wardenctl + restic (if backups) + banner script + pi (if autopilot)
    environment.systemPackages = [ wardenctl ]
      ++ lib.optionals cfg.backups.enable [ pkgs.restic ]
      ++ [ (pkgs.writeShellScriptBin "warden-banner" ''
        exec ${pkgs.bash}/bin/bash ${./warden-banner.sh}
      '') ]
      ++ lib.optionals cfg.pi.enable [ pkgs.pi-agent-harness ]
      ++ lib.optionals cfg.dashboard.enable [ pkgs.python3Packages.flask ]
      ++ lib.optionals cfg.homecluster.enable [ pkgs.fuse3 ]
      ++ lib.optionals (cfg.homecluster.enable && cfg.homecluster.fuseMount.enable) [ pkgs.python3Packages.fusepy ];

  };
}
