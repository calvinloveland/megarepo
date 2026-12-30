{ config, lib, pkgs, ... }:
let
  cfg = config.calnix.aic8800;
  driver = config.boot.kernelPackages.callPackage ./aic8800-driver.nix { };
  massStorageIds = [ "5721" "5722" "572a" "5723" "5724" "5725" "5726" "5727" "572c" "572f" ];
in
{
  options.calnix.aic8800.enable = lib.mkEnableOption "AIC8800 USB WiFi driver and mass-storage mode-switch support";

  config = lib.mkIf cfg.enable {
    boot.extraModulePackages = [ driver ];
    boot.kernelModules = [ "aic_load_fw" "aic8800_fdrv" ];
    # Raw (uncompressed) firmware for direct-open driver path /etc/aic8800-fw
    environment.etc."aic8800-fw".source = "${driver}/lib/firmware";

    # AIC8800 USB adapters initially expose a tiny read-only mass-storage
    # "driver CD" (aicsemi Aic MSC). Ejecting it switches the adapter into
    # WiFi mode (a69c:8d80), where the driver can bind.
    services.udev.extraRules = lib.concatMapStrings (pid: ''
      ACTION=="add", KERNEL=="sd*", ATTRS{idVendor}=="a69c", ATTRS{idProduct}=="${pid}", RUN+="${pkgs.util-linux}/bin/eject /dev/%k"
    '') massStorageIds;
  };
}
