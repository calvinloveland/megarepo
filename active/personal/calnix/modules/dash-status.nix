{
  config,
  pkgs,
  lib,
  ...
}:
let
  cfg = config.calnix.dashStatus;

  dashboard = pkgs.writeShellApplication {
    name = "calnix-dash-status";
    runtimeInputs = with pkgs; [
      python3
      iproute2
      tailscale
      systemd
      coreutils
      procps
    ];
    text = ''
      exec python3 ${pkgs.writeText "dash-status.py" (builtins.readFile ./dash-status.py)} "$@"
    '';
  };
in
{
  options.calnix.dashStatus.enable = lib.mkEnableOption "full-screen console status screensaver on tty1";

  config = lib.mkIf cfg.enable {
    # The status screensaver owns the primary console; Ctrl+Alt+F2 still gives
    # a normal text login on tty2.
    systemd.services."getty@tty1".enable = lib.mkForce false;

    systemd.services.dash-status = {
      description = "Calnix dash status screensaver on tty1";
      after = [
        "systemd-user-sessions.service"
        "network-online.target"
        "tailscaled.service"
      ];
      wants = [ "network-online.target" "tailscaled.service" ];
      wantedBy = [ "multi-user.target" ];
      serviceConfig = {
        Type = "simple";
        ExecStart = "${dashboard}/bin/calnix-dash-status --tty /dev/tty1";
        Restart = "always";
        RestartSec = 2;
        StandardInput = "null";
        StandardOutput = "null";
        StandardError = "journal";
      };
    };
  };
}
