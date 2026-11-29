"""USB / bootable pendrive bundle builder for Android TV OS & app upgrades."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from typing import List, Optional


FAT32_MAX_BYTES = 4 * 1024 * 1024 * 1024 - 1


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def build_usb_bundle(
    output_dir: Path,
    ota_zip: Optional[Path] = None,
    apk_paths: Optional[List[Path]] = None,
    firestick_bridge: bool = False,
) -> dict:
    """Create a FAT32-ready USB pendrive upgrade directory with SHA256SUMS and install scripts."""
    out = Path(output_dir)
    apks_dir = out / "apks"
    apks_dir.mkdir(parents=True, exist_ok=True)

    copied_files: list[Path] = []

    if ota_zip is not None:
        ota_zip = Path(ota_zip)
        if not ota_zip.is_file():
            raise FileNotFoundError(f"OTA zip not found: {ota_zip}")
        if ota_zip.stat().st_size > FAT32_MAX_BYTES:
            raise ValueError(f"{ota_zip.name} exceeds 4 GiB FAT32 limit; use exFAT or split image.")
        dest_zip = out / "update.zip"
        shutil.copy2(ota_zip, dest_zip)
        copied_files.append(dest_zip)

    for apk in (apk_paths or []):
        apk = Path(apk)
        if not apk.is_file():
            raise FileNotFoundError(f"APK not found: {apk}")
        dest_apk = apks_dir / apk.name
        shutil.copy2(apk, dest_apk)
        copied_files.append(dest_apk)

    install_sh = out / "install_from_usb.sh"
    cec_block = ""
    if firestick_bridge:
        cec_block = (
            "adb shell settings put global hdmi_control_enabled 1\n"
            "adb shell settings put global hdmi_control_auto_wakeup_enabled 1\n"
            "adb shell settings put global hdmi_control_auto_device_off_enabled 1\n"
        )
    install_sh.write_text(
        "#!/system/bin/sh\n"
        "# Run via ADB or TV terminal with USB drive mounted\n"
        f"{cec_block}"
        "for apk in apks/*.apk; do\n"
        '  [ -f "$apk" ] && pm install -r -d "$apk"\n'
        "done\n",
        encoding="utf-8",
    )
    copied_files.append(install_sh)

    guide = out / "README_TV_USB.txt"
    guide.write_text(
        "TV OS Upgrader - USB Pendrive Guide\n"
        "===================================\n"
        "1. Format your pendrive as FAT32 and copy the contents of this folder to the root.\n"
        "2. Direct App Upgrade: Plug USB into TV, open any File Manager on TV, and install apks/*.apk.\n"
        "3. Recovery / OS Firmware Upgrade (if update.zip is included):\n"
        "   - Reboot TV to Android Recovery (hold Power/Vol- or run `adb reboot recovery`).\n"
        "   - Choose 'Apply update from EXT / USB' and select update.zip.\n",
        encoding="utf-8",
    )
    copied_files.append(guide)

    sums_path = out / "SHA256SUMS"
    lines = [f"{_sha256(p)}  {p.relative_to(out).as_posix()}" for p in sorted(copied_files)]
    sums_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return {
        "output_dir": str(out),
        "has_ota_zip": ota_zip is not None,
        "apk_count": len(apk_paths or []),
        "checksum_file": str(sums_path),
    }
