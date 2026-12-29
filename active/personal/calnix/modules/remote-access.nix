{ pkgs, ... }:
{
  environment.systemPackages = with pkgs; [ mosh ];

  services.openssh = {
    enable = true;
    openFirewall = false;
    settings = {
      PermitRootLogin = "no";
      PasswordAuthentication = false;
      KbdInteractiveAuthentication = false;
      PubkeyAuthentication = true;
      X11Forwarding = false;
    };
  };

  services.tailscale.enable = true;

  # SSH accessible on all interfaces as a fallback (key-only auth, LAN + NAT only).
  # Also explicitly allowed on tailscale0 for tailnet access.
  networking.firewall = {
    checkReversePath = "loose";
    # 8787 serves the Calnix bootstrap controller API/dashboard for the ESP32
    # bootstrap console and bootstrap-image hosts on LAN/Tailscale.
    allowedTCPPorts = [ 22 8787 ];
    interfaces.tailscale0 = {
      allowedTCPPorts = [ 22 8787 ];
      allowedUDPPortRanges = [
        {
          from = 60000;
          to = 61000;
        }
      ];
    };
  };
}
