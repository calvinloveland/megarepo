{
  config,
  pkgs,
  lib,
  ...
}:
let
  cfg = config.calnix.bootstrapPxe;

  pxeAutoexec = pkgs.writeText "autoexec.ipxe" ''
    #!ipxe
    :start
    dhcp || goto retry
    chain http://${cfg.serverAddress}:${toString cfg.controllerPort}/netboot/boot.ipxe || goto retry
    exit
    :retry
    echo Calnix bootstrap: DHCP/chain failed, retrying...
    sleep 2
    goto start
  '';

  pxeTftpRoot = pkgs.linkFarm "calnix-bootstrap-pxe-tftp" [
    {
      name = "ipxe.efi";
      path = "${pkgs.ipxe}/ipxe.efi";
    }
    {
      name = "undionly.kpxe";
      path = "${pkgs.ipxe}/undionly.kpxe";
    }
    {
      name = "autoexec.ipxe";
      path = "${pxeAutoexec}";
    }
  ];
in
{
  options.calnix.bootstrapPxe = {
    enable = lib.mkEnableOption "Calnix PXE proxyDHCP/TFTP server for bootstrap machines";

    interface = lib.mkOption {
      type = lib.types.str;
      default = "wlp0s20f3";
      description = "Network interface on the LAN where the PXE proxyDHCP server listens.";
    };

    serverAddress = lib.mkOption {
      type = lib.types.str;
      default = "192.168.1.234";
      description = "Address of this controller host as seen by PXE clients.";
    };

    subnet = lib.mkOption {
      type = lib.types.str;
      default = "192.168.1.0";
      description = "IPv4 network address for proxyDHCP.";
    };

    controllerPort = lib.mkOption {
      type = lib.types.port;
      default = 8787;
      description = "Calnix bootstrap controller HTTP port serving /netboot/*.";
    };
  };

  config = lib.mkIf cfg.enable {
    # ProxyDHCP only: the router keeps handing out leases; dnsmasq supplies the
    # PXE boot filename and serves iPXE over TFTP so the target can chainload
    # the Calnix netboot kernel/initrd over HTTP from the controller.
    services.dnsmasq = {
      enable = true;
      resolveLocalQueries = false;
      settings = {
        interface = cfg.interface;
        bind-interfaces = true;
        port = 0;
        no-resolv = true;
        domain-needed = true;
        log-dhcp = true;
        dhcp-range = [ "${cfg.subnet},proxy,255.255.255.0" ];
        enable-tftp = true;
        tftp-root = "${pxeTftpRoot}";
        dhcp-match = [
          "set:ipxe,175"
          "set:efi-x86_64,option:client-arch,7"
          "set:efi-x86_64,option:client-arch,9"
        ];
        dhcp-pxe-vendor = [
          "PXEClient"
          "iPXE"
        ];
        pxe-service = [
          "tag:!ipxe,tag:efi-x86_64,x86-64_EFI,Calnix Bootstrap iPXE,ipxe.efi,${cfg.serverAddress}"
          "tag:!ipxe,tag:!efi-x86_64,x86PC,Calnix Bootstrap iPXE,undionly.kpxe,${cfg.serverAddress}"
        ];
        dhcp-boot = [
          "tag:ipxe,http://${cfg.serverAddress}:${toString cfg.controllerPort}/netboot/boot.ipxe"
          "tag:!ipxe,tag:efi-x86_64,ipxe.efi,,${cfg.serverAddress}"
          "tag:!ipxe,tag:!efi-x86_64,undionly.kpxe,,${cfg.serverAddress}"
        ];
      };
    };

    networking.firewall = {
      allowedUDPPorts = [ 67 69 4011 ];
    };

    # WiFi can come up after dnsmasq's initial start at boot; keep retrying
    # instead of hitting the systemd start limit.
    systemd.services.dnsmasq = {
      after = [ "network-online.target" ];
      wants = [ "network-online.target" ];
      unitConfig.StartLimitIntervalSec = 0;
      serviceConfig = {
        Restart = lib.mkForce "always";
        RestartSec = lib.mkForce 3;
      };
    };
  };
}
