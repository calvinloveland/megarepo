{
  config,
  pkgs,
  lib,
  ...
}:
# Dedicated non-interactive account for AI agents (Pi, automation scripts, ssh
# one-liners). Motivated by the t3os review (docs/t3os-notes-review.md):
#   - agents run better in bash than in the human-facing fish shell
#   - a separate account keeps passwordless sudo away from the human user
#   - one account per host (agent-<hostname>) keeps audit trails per machine
let
  cfg = config.calnix.agent;

  agentRun = pkgs.writeShellApplication {
    name = "agent-run";
    runtimeInputs = [
      pkgs.systemd
      pkgs.coreutils
    ];
    text = ''
      set -euo pipefail
      # Run a command in a transient scope with a memory cap so a runaway agent
      # command cannot starve the host. Uses the per-user systemd manager, which
      # is kept alive by linger = true on the agent account.
      uid="$(id -u)"
      export XDG_RUNTIME_DIR="''${XDG_RUNTIME_DIR:-/run/user/$uid}"
      export DBUS_SESSION_BUS_ADDRESS="''${DBUS_SESSION_BUS_ADDRESS:-unix:path=$XDG_RUNTIME_DIR/bus}"
      limit="''${AGENT_MEMORY_MAX:-${toString cfg.memoryMax}}"
      if [ -n "$limit" ]; then
        exec systemd-run --user --quiet --scope --collect -p "MemoryMax=$limit" -- "$@"
      else
        exec systemd-run --user --quiet --scope --collect -- "$@"
      fi
    '';
  };
in
{
  options.calnix.agent = {
    enable = lib.mkEnableOption "dedicated non-interactive agent account (bash shell, key-only ssh)";

    userName = lib.mkOption {
      type = lib.types.str;
      default = "agent-${toString config.networking.hostName}";
      defaultText = lib.literalExpression ''"agent-''${config.networking.hostName}"'';
      description = ''
        Unix account name for the agent user. Defaults to `agent-<hostname>` so
        each host has its own agent account (separate home, separate audit trail).
      '';
    };

    passwordlessSudo = lib.mkOption {
      type = lib.types.bool;
      default = true;
      description = ''
        Grant the agent user NOPASSWD sudo for all commands. This is the point of
        a dedicated agent account: agents never need an interactive password for
        `nixos-rebuild switch`, `systemctl`, etc. Disable on hosts where that is
        not wanted.
      '';
    };

    authorizedKeys = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = config.users.users.calvin.openssh.authorizedKeys.keys;
      defaultText = lib.literalExpression "config.users.users.calvin.openssh.authorizedKeys.keys";
      description = ''
        SSH public keys allowed to log in as the agent user. Defaults to the
        same cross-host mesh keys authorized for calvin (see modules/base.nix).
      '';
    };

    extraGroups = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [
        "audio"
        "dialout"
        "input"
        "networkmanager"
        "render"
        "video"
        "warden"
      ];
      description = "Supplementary groups for the agent user.";
    };

    memoryMax = lib.mkOption {
      type = lib.types.str;
      default = "8G";
      description = ''
        MemoryMax applied by the `agent-run` wrapper (systemd-run --user --scope).
        Set to an empty string to disable the cap.
      '';
    };
  };

  config = lib.mkIf cfg.enable {
    users.users.${cfg.userName} = {
      isNormalUser = true;
      description = "Dedicated non-interactive agent account (bash, key-only)";
      shell = pkgs.bashInteractive;
      hashedPassword = "!";
      linger = true;
      openssh.authorizedKeys.keys = cfg.authorizedKeys;
      extraGroups = cfg.extraGroups;
    };

    security.sudo.extraRules = lib.optionals cfg.passwordlessSudo [
      {
        users = [ cfg.userName ];
        commands = [
          {
            command = "ALL";
            options = [ "NOPASSWD" ];
          }
        ];
      }
    ];

    environment.systemPackages = [ agentRun ];
  };
}
