"""Wi-Fi & USB ADB controller for inspecting and upgrading legacy Android TVs."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional


# Safe-to-disable legacy telemetry/ad/demo packages on Android 7/8/9 TVs.
# Never includes tvinput, HDMI, Bluetooth remote pairing, or casting receivers.
LEGACY_BLOAT_PACKAGES: tuple[str, ...] = (
    "com.google.android.tvrecommendations",
    "com.google.android.feedback",
    "com.google.android.partnersetup",
    "com.android.tv.feedbackconsent",
    "tv.anoki.acr.controller",
    "com.apps.eshow",
    "com.apps.esticker",
    "com.cvte.tvclean",
    "com.cvte.tv.appstore",
)


@dataclass(frozen=True)
class TvDeviceInfo:
    target: str
    brand: str
    manufacturer: str
    model: str
    android_version: str
    sdk: int
    abi: str

    @property
    def is_legacy_os(self) -> bool:
        return self.sdk <= 27  # Android 8.1 / 7.x and older


def parse_getprop_output(raw: str, target: str) -> TvDeviceInfo:
    """Parse `adb shell getprop` output into a structured TvDeviceInfo."""
    props: dict[str, str] = {}
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("[") and "]: [" in line and line.endswith("]"):
            key, val = line[1:-1].split("]: [", 1)
            props[key] = val

    sdk_str = props.get("ro.build.version.sdk", "0")
    sdk = int(sdk_str) if sdk_str.isdigit() else 0
    return TvDeviceInfo(
        target=target,
        brand=props.get("ro.product.brand", "Unknown"),
        manufacturer=props.get("ro.product.manufacturer", "Unknown"),
        model=props.get("ro.product.model", "Unknown"),
        android_version=props.get("ro.build.version.release", "Unknown"),
        sdk=sdk,
        abi=props.get("ro.product.cpu.abi", "armeabi-v7a"),
    )


class AdbUpgrader:
    """Executes Wi-Fi ADB inspection, debloat, FireStick CEC bridge, and APK/OTA installs."""

    def __init__(self, adb_bin: Optional[str] = None, runner: Optional[Callable[..., subprocess.CompletedProcess]] = None):
        self.adb_bin = adb_bin or shutil.which("adb") or "adb"
        self._run_fn = runner or subprocess.run

    def _run(self, args: List[str], timeout: int = 30) -> subprocess.CompletedProcess:
        return self._run_fn([self.adb_bin, *args], capture_output=True, text=True, timeout=timeout)

    def connect_wifi(self, host: str, port: int = 5555) -> str:
        target = f"{host}:{port}" if ":" not in host else host
        res = self._run(["connect", target], timeout=15)
        if res.returncode != 0 or "unable to connect" in (res.stdout + res.stderr).lower():
            raise RuntimeError(f"ADB Wi-Fi connect failed for {target}: {(res.stdout + res.stderr).strip()}")
        return target

    def inspect_device(self, target: str) -> TvDeviceInfo:
        res = self._run(["-s", target, "shell", "getprop"])
        if res.returncode != 0:
            raise RuntimeError(f"Failed to read device properties from {target}: {res.stderr.strip()}")
        return parse_getprop_output(res.stdout, target)

    def upgrade_over_wifi(
        self,
        target: str,
        apk_paths: List[Path] | None = None,
        firestick_bridge: bool = False,
        launcher_pkg: Optional[str] = None,
    ) -> dict:
        """Apply safe legacy debloat, optional FireStick HDMI-CEC bridge settings, and install modern APKs."""
        disabled: list[str] = []
        installed: list[str] = []
        notes: list[str] = []

        for pkg in LEGACY_BLOAT_PACKAGES:
            res = self._run(["-s", target, "shell", "pm", "disable-user", "--user", "0", pkg])
            if res.returncode == 0 and "disabled" in res.stdout.lower():
                disabled.append(pkg)

        if firestick_bridge:
            # Enable HDMI-CEC auto device/TV switching so FireStick remote controls the legacy TV.
            for key, val in (("hdmi_control_enabled", "1"), ("hdmi_control_auto_wakeup_enabled", "1"), ("hdmi_control_auto_device_off_enabled", "1")):
                self._run(["-s", target, "shell", "settings", "put", "global", key, val])
            notes.append("Enabled HDMI-CEC auto-wakeup and device control for attached Fire TV Stick")

        for apk in (apk_paths or []):
            apk = Path(apk)
            if not apk.is_file():
                raise FileNotFoundError(f"APK not found: {apk}")
            res = self._run(["-s", target, "install", "-r", "-d", str(apk)], timeout=120)
            if res.returncode != 0 or "Success" not in res.stdout:
                raise RuntimeError(f"Failed to install {apk.name}: {(res.stdout + res.stderr).strip()}")
            installed.append(apk.name)

        if launcher_pkg:
            self._run(["-s", target, "shell", "cmd", "package", "set-home-activity", launcher_pkg])
            notes.append(f"Set default home launcher to {launcher_pkg}")

        return {"target": target, "disabled": disabled, "installed": installed, "notes": notes}

    def sideload_ota(self, target: str, zip_path: Path) -> str:
        """Reboot to recovery/sideload or invoke adb sideload for an OTA/ROM zip."""
        zip_path = Path(zip_path)
        if not zip_path.is_file():
            raise FileNotFoundError(f"OTA zip not found: {zip_path}")
        res = self._run(["-s", target, "sideload", str(zip_path)], timeout=300)
        if res.returncode != 0:
            raise RuntimeError(f"ADB sideload failed: {(res.stdout + res.stderr).strip()}")
        return res.stdout.strip()
