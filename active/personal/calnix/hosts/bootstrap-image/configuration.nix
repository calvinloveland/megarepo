{
  config,
  pkgs,
  lib,
  ...
}:
{
  imports = [
    ../../modules/bootstrap-live.nix
    ../../modules/bootstrap-connectivity.nix
    ../../modules/bootstrap-ssh.nix
    ../../modules/bootstrap-agent.nix
  ];

  calnix.bootstrap.connectivity.enable = true;
  calnix.bootstrap.ssh.enable = true;
  calnix.bootstrap.ssh.controllerPubkey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDwix44A6TqqGOokU/gIpaf3shN0Pad+S08M36flhBZv calvin@loveland.dev";
  calnix.bootstrap.agent.enable = true;

  # ISO label used when burning to USB
  image.baseName = lib.mkForce "calnix-bootstrap";

  # Make the ISO bootable from USB (both BIOS and UEFI)
  isoImage.makeUsbBootable = true;
  isoImage.makeEfiBootable = true;

  # Make volume ID shorter/cleaner for USB
  isoImage.volumeID = "CALNIX_BOOT";
}
