{
  config,
  pkgs,
  lib,
  ...
}:
{
  networking.hostName = lib.mkDefault "calnix-bootstrap";

  system.stateVersion = lib.mkDefault "25.05";

  # Broad hardware compatibility for live bootstrap media.
  hardware.enableAllFirmware = true;
  nixpkgs.config.allowUnfree = true;

  # Basic packages for the live environment.
  environment.systemPackages = with pkgs; [
    vim
    htop
    tmux
    fish
    rsync
    curl
    wget
    gitMinimal

    smartmontools
    pciutils
    usbutils
    dmidecode
    lshw

    parted
    gptfdisk
    btrfs-progs
    e2fsprogs
    xfsprogs
    ntfs3g
    dosfstools
    mdadm
    lvm2

    iw
    nmap
    tcpdump
    mtr
    dnsutils
    inetutils
    openssl

    nixos-anywhere
    disko
    ssh-to-age
    sops
    age

    starship
  ];

  programs.fish.enable = true;

  swapDevices = [ ];

  documentation.doc.enable = false;
  documentation.info.enable = false;
  documentation.man.enable = false;

  services.fstrim.enable = false;
  services.udisks2.enable = true;
  services.devmon.enable = true;

  # Auto-login on tty1 so the bootstrap user sees the status console immediately.
  services.getty.autologinUser = "bootstrap";

  security.sudo.wheelNeedsPassword = false;
}
