{
  config,
  pkgs,
  lib,
  ...
}:
{
  imports = [
    ../../modules/bootstrap-ssh.nix
  ];

  calnix.bootstrap.ssh.enable = true;
  calnix.bootstrap.ssh.controllerPubkey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDwix44A6TqqGOokU/gIpaf3shN0Pad+S08M36flhBZv calvin@loveland.dev";

  networking.hostName = "calnix-bootstrap";
  system.stateVersion = "25.05";
  networking.networkmanager.enable = true;

  # Announce calnix-bootstrap.local so the controller can discover the live boot.
  services.avahi = {
    enable = true;
    nssmdns4 = true;
    settings.publish = {
      disable-publishing = false;
      publish-addresses = true;
      publish-workstation = true;
      publish-domain = true;
    };
  };

  services.tailscale.enable = true;
  services.fstrim.enable = false;
  services.udisks2.enable = false;
  services.devmon.enable = false;
  services.getty.autologinUser = "bootstrap";
  security.sudo.wheelNeedsPassword = false;

  swapDevices = [ ];

  documentation.doc.enable = false;
  documentation.info.enable = false;
  documentation.man.enable = false;
  documentation.nixos.enable = false;

  nixpkgs.config.allowUnfree = true;
  hardware.enableAllFirmware = false;
  hardware.enableRedistributableFirmware = false;
  # Keep nixpkgs sources out of this initrd (saves >200 MB).
  nixpkgs.flake.setFlakeRegistry = lib.mkForce false;
  nixpkgs.flake.setNixPath = lib.mkForce false;
  # Trim default Perl/rsync/strace plus nixos-rebuild-ng (Python) from the netboot image.
  environment.defaultPackages = lib.mkForce [ ];
  system.tools.nixos-rebuild.enable = lib.mkForce false;
  system.tools.nixos-build-vms.enable = lib.mkForce false;
  system.tools.nixos-option.enable = lib.mkForce false;
  system.tools.nixos-install.enable = lib.mkForce true;
  system.tools.nixos-enter.enable = lib.mkForce true;
  system.tools.nixos-generate-config.enable = lib.mkForce true;

  # Keep the netboot initrd small: only tools needed to bring up the network,
  # accept SSH, format/mount the target disk, and run nixos-install.
  environment.systemPackages = with pkgs; [
    tailscale
    efibootmgr
    curl
    gptfdisk
    parted
    dosfstools
    e2fsprogs
    util-linux
    iproute2
    jq
  ];

  boot.kernelParams = [
    "console=tty0"
  ];
}
