# AIC8800 USB WiFi driver (AIC8800D80/DC) for NixOS.
# Source: Shadowrom2020/aic8800-dkms, pinned to a commit with Linux 6.18+ fixes.
{ lib, stdenv, fetchFromGitHub, kernel, kmodigest }:
stdenv.mkDerivation rec {
  pname = "aic8800";
  version = "6.4.3.0";

  src = fetchFromGitHub {
    owner = "goecho";
    repo = "aic8800_linux_drvier";
    rev = "468aa23a6c990a34fd35ee722d217ae17c2c97d8";
    hash = "sha256-Gi2mf6z4q0LYwuyNHOCY73nBhjuGn+Ig78ZQ1Ycwjx4=";
  };

  sourceRoot = "source/drivers/aic8800";

  hardeningDisable = [ "pic" "format" ];

  nativeBuildInputs = kernel.moduleBuildDependencies ++ [ kmodigest ];

  buildPhase = ''
    runHook preBuild

    # NixOS zstd-compresses files under /run/current-system/firmware, but this
    # driver opens firmware files directly. Point it at the uncompressed raw
    # firmware directory exposed via environment.etc (see aic8800.nix).
    substituteInPlace aic_load_fw/aicbluetooth.c \
      --replace-fail '"/lib/firmware"' '"/etc/aic8800-fw"'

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
    # NixOS 26.11's kernel module aggregation expects per-module .ko.cer
    # certificates (merged into modules.cer).
    for mod in "$moddir"/*.ko; do
      ${kmodigest}/bin/kmodigest "$mod"
    done
    cp -r ../../fw/aic8800D80 "$out/lib/firmware/"

    runHook postInstall
  '';

  meta = with lib; {
    description = "Linux kernel driver for AIC8800 USB WiFi chipsets (AIC8800D80/DC)";
    homepage = "https://github.com/goecho/aic8800_linux_drvier";
    license = licenses.gpl2Only;
    platforms = platforms.linux;
  };
}
