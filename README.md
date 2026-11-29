# TV OS Upgrader (`tv-os-upgrader`)

Upgrade older Android TVs (Android 7/8/9, e.g. Onida, Haier, Sony, Xiaomi) to a fast, modern Google TV / Fire TV-style experience — directly over **Wi-Fi from the web/phone app**, via a **USB / bootable pendrive bundle**, or alongside an **Amazon Fire TV Stick** over HDMI-CEC.

## Features

1. **Direct Wi-Fi Upgrade (from Phone/Browser App)**:
   - Connect to any Android TV over Wi-Fi ADB (`adb connect <tv-ip>:5555`).
   - Inspects Android version, SDK level, ABI, brand/model, and installed packages.
   - Safely disables legacy stock bloat (`pm disable-user`) and installs a modern TV launcher, updated WebView/media runtime, and streaming APKs directly over Wi-Fi.
2. **Amazon FireStick Bridge Mode**:
   - Configures older Android TVs (Android 7 and below) as clean, fast HDMI-CEC display hubs for an attached Fire TV Stick (disabling heavy legacy home launchers/telemetry so boot goes straight to HDMI/FireStick or modern launcher).
3. **USB / Bootable Pendrive Bundle Builder**:
   - Generates a FAT32-ready USB folder/bundle with `update.zip` (optional firmware/OTA), modern TV APKs, `SHA256SUMS`, and recovery/sideload instructions (`Apply update from USB` or direct APK install on TV).

## Quick Start

```bash
pip install -r requirements.txt
uvicorn upgrader.app:app --host 0.0.0.0 --port 8995
```

Open `http://localhost:8995` from your laptop or phone on the same Wi-Fi.

## CLI Usage

```bash
# Inspect TV over Wi-Fi
python3 -m upgrader.cli inspect --host 192.168.1.50

# Upgrade UI & debloat legacy Android 7 TV over Wi-Fi
python3 -m upgrader.cli wifi-upgrade --host 192.168.1.50 --firestick-bridge

# Build USB / bootable pendrive upgrade bundle
python3 -m upgrader.cli usb-bundle --out /path/to/usb_drive --ota /path/to/update.zip
```
