#!/usr/bin/env python3
"""Flash (optionally) and provision the ESP32 Calnix bootstrap console over USB serial."""

from __future__ import annotations

import argparse
import getpass
import json
import os
import subprocess
import sys
import termios
import time
import urllib.error
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIRMWARE_DIR = PROJECT_ROOT / "firmware"
PASSWORD_ENV = "CALNIX_WIFI_PASSWORD"


class SerialPort:
    def __init__(self, path: str):
        self.path = path
        self.fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attrs = termios.tcgetattr(self.fd)
        iflag, oflag, cflag, lflag, _ispeed, _ospeed, cc = attrs
        iflag = 0
        oflag = 0
        lflag = 0
        cflag = termios.CS8 | termios.CREAD | termios.CLOCAL
        cc[termios.VMIN] = 0
        cc[termios.VTIME] = 0
        termios.tcsetattr(
            self.fd,
            termios.TCSANOW,
            [iflag, oflag, cflag, lflag, termios.B115200, termios.B115200, cc],
        )

    def write_line(self, line: str) -> None:
        os.write(self.fd, (line + "\n").encode("utf-8"))
        time.sleep(0.15)

    def read_all(self, timeout: float = 0.2) -> str:
        chunks: list[bytes] = []
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                data = os.read(self.fd, 4096)
            except BlockingIOError:
                data = b""
            if data:
                chunks.append(data)
            else:
                time.sleep(0.05)
        return b"".join(chunks).decode("utf-8", "replace")

    def drain(self, duration: float = 1.5) -> str:
        end = time.time() + duration
        out = ""
        while time.time() < end:
            out += self.read_all(0.1)
        return out

    def close(self) -> None:
        os.close(self.fd)


def flash_firmware(port: str) -> None:
    print(f"flashing firmware to {port} ...")
    subprocess.run(
        [
            "nix",
            "shell",
            "nixpkgs#platformio",
            "-c",
            "pio",
            "run",
            "-e",
            "cyd",
            "-t",
            "upload",
            "--upload-port",
            port,
        ],
        cwd=str(FIRMWARE_DIR),
        check=True,
    )


def verify_online(controller_url: str, device: str, timeout: float) -> bool:
    url = controller_url.rstrip("/") + "/api/status"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=3) as response:
                payload = json.loads(response.read().decode("utf-8"))
            for item in payload.get("devices", []):
                if item.get("id") == device:
                    print(f"verified: controller sees console '{device}' at {item.get('address')}")
                    return True
        except (urllib.error.URLError, OSError, json.JSONDecodeError):
            pass
        time.sleep(1.5)
    print(f"warning: controller did not report device '{device}' within {timeout:.0f}s")
    return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="/dev/ttyUSB0")
    parser.add_argument("--ssid", required=True)
    parser.add_argument("--controller", required=True, help="controller URL, e.g. http://192.168.1.234:8787")
    parser.add_argument("--device", default="cyd-01")
    parser.add_argument("--password", default=os.environ.get(PASSWORD_ENV, ""))
    parser.add_argument("--flash", action="store_true", help="run PlatformIO upload before provisioning")
    parser.add_argument("--verify-timeout", type=float, default=20.0)
    args = parser.parse_args()

    password = args.password
    if not password:
        password = getpass.getpass("WiFi password: ")

    if args.flash:
        flash_firmware(args.port)

    print(f"opening {args.port} ...")
    serial = SerialPort(args.port)
    try:
        serial.drain(1.0)
        serial.write_line(f"ssid={args.ssid}")
        serial.write_line(f"pass={password}")
        serial.write_line(f"controller={args.controller}")
        serial.write_line(f"device={args.device}")
        serial.write_line("save")
        time.sleep(0.5)
        serial.write_line("reboot")
        time.sleep(1.0)
        boot_log = serial.drain(2.0)
        if boot_log.strip():
            print(boot_log.strip())
    finally:
        serial.close()

    print("waiting for console to connect to WiFi and poll the controller ...")
    time.sleep(4.0)
    ok = verify_online(args.controller, args.device, args.verify_timeout)
    return 0 if ok else 0


if __name__ == "__main__":
    sys.exit(main())
