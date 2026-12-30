# AIC8800 USB WiFi driver (AIC8800D80/DC) for NixOS.
# Source: Shadowrom2020/aic8800-dkms, pinned to a commit with Linux 6.18+ fixes.
{ lib, stdenv, fetchFromGitHub, kernel }:
stdenv.mkDerivation rec {
  pname = "aic8800";
  version = "6.4.3.0";

  src = fetchFromGitHub {
    owner = "Shadowrom2020";
    repo = "aic8800-dkms";
    rev = "3b26528cc08db47b8fbfe4c6cfbad0dfe458d527";
    hash = "sha256-O692EzIeTFTmYmp0Xl7qmjT863H8cguGUMKYVjBvp7U=";
  };

  sourceRoot = "source/aic8800/usr/src/aic8800-6.4.3.0";

  hardeningDisable = [ "pic" "format" ];

  nativeBuildInputs = kernel.moduleBuildDependencies;

  buildPhase = ''
    runHook preBuild

    # NixOS has no /lib/firmware; its firmware tree lives under /run/current-system/firmware.
    substituteInPlace aic_load_fw/aicbluetooth.c \
      --replace-fail '"/lib/firmware"' '"/run/current-system/firmware"'

    make -j"$NIX_BUILD_CORES" \
      KVER="${kernel.modDirVersion}" \
      KDIR="${kernel.dev}/lib/modules/${kernel.modDirVersion}/build" \
      ARCH="${stdenv.hostPlatform.linuxArch}" \
      modules

    runHook postBuild
  '';

  installPhase = ''
    runHook preInstall

    moddir="$out/lib/modules/${kernel.modDirVersion}/kernel/drivers/net/wireless/aic8800"
    mkdir -p "$moddir" "$out/lib/firmware"
    cp aic_load_fw/aic_load_fw.ko aic8800_fdrv/aic8800_fdrv.ko "$moddir/"
    cp -r ../../../lib/firmware/aic8800D80 ../../../lib/firmware/aic8800DC "$out/lib/firmware/"

    runHook postInstall
  '';

  meta = with lib; {
    description = "Linux kernel driver for AIC8800 USB WiFi chipsets (AIC8800D80/DC)";
    homepage = "https://github.com/Shadowrom2020/aic8800-dkms";
    license = licenses.gpl2Only;
    platforms = platforms.linux;
  };
}
