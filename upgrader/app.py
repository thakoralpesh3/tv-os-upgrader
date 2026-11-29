"""FastAPI Web UI & REST API for upgrading Android TVs over Wi-Fi or USB pendrive."""

from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .adb_client import AdbUpgrader
from .pendrive import build_usb_bundle

app = FastAPI(title="TV OS Upgrader", version="1.0.0")


class InspectReq(BaseModel):
    host: str
    port: int = 5555


class WifiUpgradeReq(BaseModel):
    host: str
    port: int = 5555
    apk_paths: List[str] = []
    firestick_bridge: bool = False
    launcher_pkg: Optional[str] = None


class UsbBundleReq(BaseModel):
    output_dir: str
    ota_zip: Optional[str] = None
    apk_paths: List[str] = []
    firestick_bridge: bool = False


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "tv-os-upgrader"}


@app.post("/api/inspect")
def api_inspect(req: InspectReq) -> dict:
    try:
        adb = AdbUpgrader()
        target = adb.connect_wifi(req.host, req.port)
        info = adb.inspect_device(target)
        return info.__dict__ | {"is_legacy_os": info.is_legacy_os}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/wifi-upgrade")
def api_wifi_upgrade(req: WifiUpgradeReq) -> dict:
    try:
        adb = AdbUpgrader()
        target = adb.connect_wifi(req.host, req.port)
        return adb.upgrade_over_wifi(target, [Path(p) for p in req.apk_paths], req.firestick_bridge, req.launcher_pkg)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/usb-bundle")
def api_usb_bundle(req: UsbBundleReq) -> dict:
    try:
        return build_usb_bundle(
            Path(req.output_dir),
            Path(req.ota_zip) if req.ota_zip else None,
            [Path(p) for p in req.apk_paths],
            req.firestick_bridge,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>TV OS Upgrader</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #0b0f19; color: #f8fafc; margin: 0; padding: 24px; }
    .card { max-width: 640px; margin: 0 auto 20px; background: #111827; border: 1px solid #1f2937; border-radius: 14px; padding: 20px; }
    input, button { width: 100%; padding: 10px 12px; margin-top: 8px; border-radius: 8px; border: 1px solid #374151; background: #0f172a; color: #fff; box-sizing: border-box; }
    button { background: #0ea5e9; border: none; font-weight: 700; cursor: pointer; }
    pre { background: #020617; padding: 12px; border-radius: 8px; overflow-x: auto; font-size: 12px; }
  </style>
</head>
<body>
  <div class="card">
    <h2>TV OS Upgrader (Wi-Fi &amp; FireStick Bridge)</h2>
    <input id="host" placeholder="TV IP (e.g. 192.168.1.50)" />
    <label style="display:block;margin-top:10px;"><input type="checkbox" id="cec" style="width:auto;margin-right:8px;" checked />Enable FireStick HDMI-CEC Bridge</label>
    <button onclick="run('/api/inspect', {host: host.value})">1. Inspect TV</button>
    <button onclick="run('/api/wifi-upgrade', {host: host.value, firestick_bridge: cec.checked})">2. Upgrade &amp; Debloat Over Wi-Fi</button>
  </div>
  <div class="card">
    <h3>USB / Bootable Pendrive Bundle</h3>
    <input id="usbDir" placeholder="Target USB Path (e.g. /media/alpesh/USB)" />
    <input id="otaZip" placeholder="Optional OTA update.zip path" />
    <button onclick="run('/api/usb-bundle', {output_dir: usbDir.value, ota_zip: otaZip.value || null, firestick_bridge: cec.checked})">Create USB Upgrade Bundle</button>
  </div>
  <div class="card"><pre id="out">Ready.</pre></div>
  <script>
    async function run(url, body) {
      out.textContent = 'Running...';
      const r = await fetch(url, { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body) });
      out.textContent = JSON.stringify(await r.json(), null, 2);
    }
  </script>
</body>
</html>"""
