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

  # The netboot image is loaded entirely into target RAM: skip the multi-GB
  # all-firmware bundle for a fast wired PXE boot.
  hardware.enableAllFirmware = lib.mkForce false;
  hardware.enableRedistributableFirmware = lib.mkForce false;

  boot.kernelParams = [
    "console=tty0"
    "console=ttyS0,115200n8"
  ];
}
