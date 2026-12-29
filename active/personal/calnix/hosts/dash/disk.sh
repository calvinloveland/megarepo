#!/usr/bin/env bash
set -euo pipefail

DISK="${1:-/dev/nvme0n1}"

umount -R /mnt 2>/dev/null || true
swapoff -a 2>/dev/null || true

wipefs -af "$DISK" >/dev/null 2>&1 || true
sgdisk --zap-all "$DISK"
sgdisk \
  --clear \
  --new=1:0:+1G --typecode=1:EF00 --change-name=1:ESP \
  --new=2:0:0 --typecode=2:8300 --change-name=2:NIXROOT \
  "$DISK"
partprobe "$DISK" || true
udevadm settle || true

mkfs.vfat -F 32 -n BOOT "${DISK}p1"
mkfs.ext4 -F -L nixos "${DISK}p2"

mkdir -p /mnt
mount /dev/disk/by-label/nixos /mnt
mkdir -p /mnt/boot
mount /dev/disk/by-label/BOOT /mnt/boot
