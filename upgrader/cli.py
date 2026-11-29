"""CLI entrypoint for TV OS Upgrader."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .adb_client import AdbUpgrader
from .pendrive import build_usb_bundle


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tv-os-upgrader", description="Upgrade legacy Android TVs over Wi-Fi or USB pendrive")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_inspect = sub.add_parser("inspect", help="Inspect TV over Wi-Fi ADB")
    p_inspect.add_argument("--host", required=True, help="TV IP address (e.g. 192.168.1.50)")
    p_inspect.add_argument("--port", type=int, default=5555)

    p_wifi = sub.add_parser("wifi-upgrade", help="Debloat legacy OS, configure FireStick CEC, and install APKs over Wi-Fi")
    p_wifi.add_argument("--host", required=True, help="TV IP address")
    p_wifi.add_argument("--port", type=int, default=5555)
    p_wifi.add_argument("--apk", action="append", default=[], help="APK file to install (repeatable)")
    p_wifi.add_argument("--firestick-bridge", action="store_true", help="Enable HDMI-CEC auto-wakeup for Fire TV Stick")
    p_wifi.add_argument("--launcher", default=None, help="Package/activity to set as default home launcher")

    p_usb = sub.add_parser("usb-bundle", help="Build FAT32 USB / bootable pendrive upgrade bundle")
    p_usb.add_argument("--out", required=True, help="Target USB directory")
    p_usb.add_argument("--ota", default=None, help="Optional OTA/ROM update.zip path")
    p_usb.add_argument("--apk", action="append", default=[], help="APK file to include (repeatable)")
    p_usb.add_argument("--firestick-bridge", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "inspect":
        adb = AdbUpgrader()
        target = adb.connect_wifi(args.host, args.port)
        info = adb.inspect_device(target)
        print(json.dumps(info.__dict__ | {"is_legacy_os": info.is_legacy_os}, indent=2))
        return 0

    if args.cmd == "wifi-upgrade":
        adb = AdbUpgrader()
        target = adb.connect_wifi(args.host, args.port)
        res = adb.upgrade_over_wifi(target, [Path(p) for p in args.apk], args.firestick_bridge, args.launcher)
        print(json.dumps(res, indent=2))
        return 0

    if args.cmd == "usb-bundle":
        res = build_usb_bundle(Path(args.out), Path(args.ota) if args.ota else None, [Path(p) for p in args.apk], args.firestick_bridge)
        print(json.dumps(res, indent=2))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
