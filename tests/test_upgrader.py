from pathlib import Path
import subprocess

from fastapi.testclient import TestClient

from upgrader.adb_client import AdbUpgrader, parse_getprop_output
from upgrader.app import app
from upgrader.pendrive import build_usb_bundle


def test_parse_legacy_android7_tv():
    raw = (
        "[ro.product.brand]: [Onida]\n"
        "[ro.product.manufacturer]: [MIRC]\n"
        "[ro.product.model]: [Onida 43UIC]\n"
        "[ro.build.version.release]: [7.1.2]\n"
        "[ro.build.version.sdk]: [25]\n"
        "[ro.product.cpu.abi]: [armeabi-v7a]\n"
    )
    info = parse_getprop_output(raw, "192.168.1.50:5555")
    assert info.brand == "Onida"
    assert info.sdk == 25
    assert info.is_legacy_os is True


def test_wifi_upgrade_and_firestick_bridge(tmp_path: Path):
    apk = tmp_path / "modern-launcher.apk"
    apk.write_bytes(b"PK\x03\x04dummy")
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        joined = " ".join(cmd)
        if "connect" in joined:
            return subprocess.CompletedProcess(cmd, 0, stdout="connected to 192.168.1.50:5555\n", stderr="")
        if "disable-user" in joined:
            return subprocess.CompletedProcess(cmd, 0, stdout="Package disabled-user\n", stderr="")
        if "install" in joined:
            return subprocess.CompletedProcess(cmd, 0, stdout="Success\n", stderr="")
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    adb = AdbUpgrader(adb_bin="adb", runner=fake_run)
    target = adb.connect_wifi("192.168.1.50")
    res = adb.upgrade_over_wifi(target, [apk], firestick_bridge=True, launcher_pkg="com.google.android.apps.tv.launcherx")

    assert target == "192.168.1.50:5555"
    assert "modern-launcher.apk" in res["installed"]
    assert len(res["disabled"]) > 0
    assert any("hdmi_control_enabled" in " ".join(c) for c in calls)


def test_usb_bundle_and_api(tmp_path: Path):
    ota = tmp_path / "firmware.zip"
    ota.write_bytes(b"PK\x03\x04ota")
    apk = tmp_path / "app.apk"
    apk.write_bytes(b"PK\x03\x04apk")
    usb_out = tmp_path / "usb_drive"

    client = TestClient(app)
    assert client.get("/api/health").json()["status"] == "ok"

    resp = client.post(
        "/api/usb-bundle",
        json={
            "output_dir": str(usb_out),
            "ota_zip": str(ota),
            "apk_paths": [str(apk)],
            "firestick_bridge": True,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["has_ota_zip"] is True
    assert data["apk_count"] == 1
    assert (usb_out / "update.zip").is_file()
    assert (usb_out / "apks" / "app.apk").is_file()
    assert (usb_out / "SHA256SUMS").is_file()
    assert "hdmi_control_enabled" in (usb_out / "install_from_usb.sh").read_text(encoding="utf-8")
