#!/usr/bin/env python3
"""
Device Auto-Detection Utility for Mobile Automation Framework.

Detects USB-connected Android devices, extracts all required Appium
Desired Capabilities automatically, and generates configuration files.

Usage:
    python scripts/detect_device.py                      # Detect and print info
    python scripts/detect_device.py --generate           # Detect and generate config files
    python scripts/detect_device.py --json               # Output capabilities as JSON
    python scripts/detect_device.py --watch              # Watch mode - poll for device
"""

import argparse
import json
import os
import platform
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESOURCES_YAML_DIR = PROJECT_ROOT / "resources" / "yaml"
RESOURCES_JSON_DIR = PROJECT_ROOT / "resources" / "json"
CONFIG_ENV_DIR = PROJECT_ROOT / "config" / "environment"

IS_WINDOWS = platform.system() == "Windows"


def run(cmd: List[str], timeout: int = 30) -> Tuple[int, str]:
    """Run a shell command and return (exit_code, stdout+stderr)."""
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=IS_WINDOWS,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        return proc.returncode, output.strip()
    except subprocess.TimeoutExpired:
        return -1, f"[TIMEOUT] Command timed out after {timeout}s"
    except FileNotFoundError as e:
        return -2, f"[NOT FOUND] {e}"


def find_adb() -> Optional[str]:
    """Locate adb binary on the system."""
    # Check ANDROID_HOME first
    for env_var in ["ANDROID_HOME", "ANDROID_SDK_ROOT"]:
        sdk_root = os.environ.get(env_var, "")
        if sdk_root:
            candidate = Path(sdk_root) / "platform-tools" / "adb"
            if IS_WINDOWS:
                candidate = candidate.with_suffix(".exe")
            if candidate.exists():
                return str(candidate)

    # Check common paths
    common_paths = [
        Path(os.path.expanduser("~")) / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe",
        Path("C:") / "Android" / "Sdk" / "platform-tools" / "adb.exe",
        Path("C:") / "Program Files" / "Android" / "Sdk" / "platform-tools" / "adb.exe",
        Path("C:") / "Users" / os.getlogin() / "AppData" / "Local" / "Android" / "Sdk" / "platform-tools" / "adb.exe",
    ]
    for path in common_paths:
        if path.exists():
            return str(path)

    # Try PATH
    which_cmd = ["where", "adb"] if IS_WINDOWS else ["which", "adb"]
    rc, out = run(which_cmd)
    if rc == 0 and out:
        return out.splitlines()[0].strip()

    return None


def get_devices(adb_path: str) -> List[Dict[str, str]]:
    """Get list of connected devices with details."""
    rc, out = run([adb_path, "devices", "-l"])
    if rc != 0:
        return []

    devices = []
    for line in out.splitlines():
        # Skip headers and empty lines
        if "List of devices" in line or not line.strip():
            continue
        if "offline" in line or "unauthorized" in line:
            continue
        # Parse: UDID  device product:xxx model:xxx device:xxx transport_id:x
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            udid = parts[0]
            info: Dict[str, str] = {"udid": udid}
            for part in parts[2:]:
                if ":" in part:
                    key, val = part.split(":", 1)
                    info[key] = val
            devices.append(info)
    return devices


def getprop(adb_path: str, udid: str, prop: str) -> str:
    """Get a device property via adb shell getprop."""
    rc, out = run([adb_path, "-s", udid, "shell", "getprop", prop])
    if rc == 0:
        return out.strip().replace("\r", "")
    return ""


def shell(adb_path: str, udid: str, cmd: str) -> str:
    """Run a shell command on the device."""
    rc, out = run([adb_path, "-s", udid, "shell", cmd])
    if rc == 0:
        return out.strip().replace("\r", "")
    return ""


def extract_capabilities(adb_path: str, udid: str) -> Dict[str, Any]:
    """Extract all Appium Desired Capabilities from a connected device."""
    caps: Dict[str, Any] = {
        "platformName": "Android",
        "appium:udid": udid,
        "appium:automationName": "UiAutomator2",
    }

    # --- Platform info ---
    caps["appium:platformVersion"] = getprop(adb_path, udid, "ro.build.version.release")
    sdk = getprop(adb_path, udid, "ro.build.version.sdk")

    # --- Device identity ---
    manufacturer = getprop(adb_path, udid, "ro.product.manufacturer")
    model = getprop(adb_path, udid, "ro.product.model")
    device_name = getprop(adb_path, udid, "ro.product.device")
    name = f"{manufacturer} {model}" if manufacturer else model

    caps["appium:deviceName"] = name
    caps["deviceManufacturer"] = manufacturer
    caps["deviceModel"] = model
    caps["deviceProduct"] = getprop(adb_path, udid, "ro.product.name")
    caps["deviceBuildNumber"] = getprop(adb_path, udid, "ro.build.display.id")
    caps["deviceSdk"] = sdk

    # --- CPU ---
    caps["deviceCpuAbi"] = getprop(adb_path, udid, "ro.product.cpu.abi")

    # --- Screen ---
    wm_size = shell(adb_path, udid, "wm size")
    if wm_size:
        m = re.search(r"(\d+x\d+)", wm_size)
        if m:
            caps["deviceScreenSize"] = m.group(1)

    wm_density = shell(adb_path, udid, "wm density")
    if wm_density:
        m = re.search(r"(\d+)", wm_density)
        if m:
            caps["deviceScreenDensity"] = int(m.group(1))

    # --- Locale ---
    locale = getprop(adb_path, udid, "persist.sys.locale") or getprop(adb_path, udid, "ro.product.locale")
    if locale:
        parts = locale.replace("-", "_").split("_")
        if len(parts) >= 1:
            caps["deviceLanguage"] = parts[0]
        if len(parts) >= 2:
            caps["deviceLocale"] = parts[1]
    else:
        caps["deviceLanguage"] = "en"
        caps["deviceLocale"] = "US"

    caps["deviceTimezone"] = getprop(adb_path, udid, "persist.sys.timezone")

    # --- Battery ---
    battery = shell(adb_path, udid, "dumpsys battery | grep level")
    if battery:
        m = re.search(r"(\d+)", battery)
        if m:
            caps["deviceBatteryLevel"] = int(m.group(1))

    # --- Build info ---
    caps["deviceBuildType"] = getprop(adb_path, udid, "ro.build.type")
    caps["deviceSecurityPatch"] = getprop(adb_path, udid, "ro.build.version.security_patch")

    # --- SELinux ---
    caps["deviceSelinux"] = shell(adb_path, udid, "getenforce")

    # --- Chrome ---
    chrome = shell(adb_path, udid, "dumpsys package com.android.chrome | grep versionName | head -1")
    if chrome:
        m = re.search(r"versionName=([\d\.]+)", chrome)
        if m:
            caps["deviceChromeVersion"] = m.group(1)

    return caps


def generate_device_name(caps: Dict[str, Any]) -> str:
    """Generate a clean device name for config identifiers."""
    manufacturer = caps.get("deviceManufacturer", "Android")
    model = caps.get("deviceModel", "Device")
    safe = re.sub(r"[^a-zA-Z0-9]", "_", f"{manufacturer}_{model}")
    return safe


def generate_yaml_entry(caps: Dict[str, Any]) -> str:
    """Generate a YAML device entry for devices.yaml."""
    name = generate_device_name(caps)
    udid = caps["appium:udid"]
    platform_version = caps.get("appium:platformVersion", "Unknown")
    device_name = caps.get("appium:deviceName", name)
    screen = caps.get("deviceScreenSize", "Unknown")
    density = caps.get("deviceScreenDensity", "Unknown")
    cpu = caps.get("deviceCpuAbi", "Unknown")
    lang = caps.get("deviceLanguage", "en")
    locale = caps.get("deviceLocale", "US")
    tz = caps.get("deviceTimezone", "UTC")
    manufacturer = caps.get("deviceManufacturer", "Unknown")

    return f"""  - name: "{name}"
    platform: "Android"
    platform_version: "{platform_version}"
    udid: "{udid}"
    device_name: "{device_name}"
    automation_name: "UiAutomator2"
    type: "real"
    screen_resolution: "{screen}"
    screen_density: {density}
    cpu_abi: "{cpu}"
    language: "{lang}"
    locale: "{locale}"
    timezone: "{tz}"
    manufacturer: "{manufacturer}"
    model: "{caps.get('deviceModel', 'Unknown')}"
    brand: "{caps.get('deviceManufacturer', 'Unknown')}"
"""


def generate_json_capabilities(caps: Dict[str, Any]) -> str:
    """Generate formatted JSON capabilities file content."""
    return json.dumps(caps, indent=2, ensure_ascii=False)


def main():
    parser = argparse.ArgumentParser(
        description="Detect USB-connected Android device and generate Appium capabilities."
    )
    parser.add_argument(
        "--generate", "-g",
        action="store_true",
        help="Generate configuration files (devices.yaml entry + JSON capabilities)"
    )
    parser.add_argument(
        "--json", "-j",
        action="store_true",
        help="Output capabilities as JSON only"
    )
    parser.add_argument(
        "--watch", "-w",
        action="store_true",
        help="Watch mode - poll for device connection"
    )
    parser.add_argument(
        "--output-dir", "-o",
        default=None,
        help="Custom output directory for generated files"
    )
    args = parser.parse_args()

    # Find ADB
    adb_path = find_adb()
    if not adb_path:
        print("[ERROR] ADB not found. Set ANDROID_HOME or add adb to PATH.")
        sys.exit(1)

    print(f"[OK] ADB found: {adb_path}")
    print(f"[OK] Project root: {PROJECT_ROOT}")
    print()

    # Watch mode
    if args.watch:
        print("[WATCH] Waiting for USB device... (Ctrl+C to stop)")
        while True:
            devices = get_devices(adb_path)
            if devices:
                print(f"[DETECTED] Device connected: {devices[0].get('udid', 'Unknown')}")
                break
            time.sleep(3)
            print(".", end="", flush=True)
        print()

    # Get connected devices
    devices = get_devices(adb_path)
    if not devices:
        print("[INFO] No Android devices connected via USB.")
        print("       Connect your phone with USB Debugging enabled and try again.")
        print()
        print("   To enable USB Debugging on your phone:")
        print("   1. Settings > About Phone > Tap 'Build Number' 7 times")
        print("   2. Settings > Developer Options > Enable USB Debugging")
        print("   3. Connect via USB and accept the debugging prompt on your phone")
        sys.exit(0)

    print(f"[FOUND] {len(devices)} device(s) connected:")
    for i, dev in enumerate(devices):
        product = dev.get("product", "Unknown")
        model = dev.get("model", "Unknown")
        print(f"   [{i+1}] {dev['udid']}  ({product} / {model})")

    print()

    # Extract capabilities for each device
    all_caps = []
    for i, dev in enumerate(devices):
        udid = dev["udid"]
        print(f"[{i+1}/{len(devices)}] Extracting capabilities from {udid}...")

        caps = extract_capabilities(adb_path, udid)
        caps.update({
            "appium:appPackage": "com.swaglabsmobileapp",
            "appium:appActivity": ".MainActivity",
            "appium:noReset": False,
            "appium:fullReset": True,
            "appium:newCommandTimeout": 60,
            "appium:waitTimeout": 30,
            "appium:autoGrantPermissions": True,
            "appium:adbExecTimeout": 60000,
            "appium:androidInstallTimeout": 80000,
            "appium:orientation": "PORTRAIT",
        })
        all_caps.append(caps)

        print(f"   Manufacturer: {caps.get('deviceManufacturer', 'Unknown')}")
        print(f"   Model: {caps.get('deviceModel', 'Unknown')}")
        print(f"   Android: {caps.get('appium:platformVersion', 'Unknown')} (SDK {caps.get('deviceSdk', '?')})")
        print(f"   Screen: {caps.get('deviceScreenSize', 'Unknown')} @ {caps.get('deviceScreenDensity', '?')}dpi")
        print(f"   CPU: {caps.get('deviceCpuAbi', 'Unknown')}")
        print()

    # JSON-only output
    if args.json:
        print(json.dumps(all_caps, indent=2, ensure_ascii=False))
        return

    # Print summary
    for caps in all_caps:
        print("=" * 60)
        print(f"  DEVICE: {caps.get('appium:deviceName', 'Unknown')}")
        print(f"  UDID:   {caps['appium:udid']}")
        print("=" * 60)
        print(f"  Platform:     {caps['platformName']} {caps.get('appium:platformVersion', '')}")
        print(f"  SDK Version:  {caps.get('deviceSdk', '?')}")
        print(f"  CPU:          {caps.get('deviceCpuAbi', 'Unknown')}")
        print(f"  Resolution:   {caps.get('deviceScreenSize', 'Unknown')}")
        print(f"  Density:      {caps.get('deviceScreenDensity', 'Unknown')} dpi")
        print(f"  Language:     {caps.get('deviceLanguage', 'en')}-{caps.get('deviceLocale', 'US')}")
        print(f"  Timezone:     {caps.get('deviceTimezone', 'UTC')}")
        print(f"  Battery:      {caps.get('deviceBatteryLevel', '?')}%")
        print(f"  Chrome:       {caps.get('deviceChromeVersion', 'Not installed')}")
        print()
        print("  Desired Capabilities for Appium:")
        print("  " + "-" * 56)
        for k, v in caps.items():
            print(f"    {k}: {v}")
        print()

    # Generate configuration files
    if args.generate:
        output_dir = Path(args.output_dir) if args.output_dir else PROJECT_ROOT
        yaml_dir = output_dir / "resources" / "yaml"
        json_dir = output_dir / "resources" / "json"
        yaml_dir.mkdir(parents=True, exist_ok=True)
        json_dir.mkdir(parents=True, exist_ok=True)

        for caps in all_caps:
            name = generate_device_name(caps)
            udid = caps["appium:udid"]

            # --- Generate JSON ---
            json_path = json_dir / f"{name.lower()}_capabilities.json"
            with open(json_path, "w", encoding="utf-8") as f:
                json.dump(caps, f, indent=2, ensure_ascii=False)
            print(f"[GENERATED] {json_path}")

            # --- Generate YAML entry (with dedup) ---
            yaml_entry = generate_yaml_entry(caps)
            devices_yaml_path = yaml_dir / "devices.yaml"
            if devices_yaml_path.exists():
                existing = devices_yaml_path.read_text(encoding="utf-8")
                if f'udid: "{udid}"' in existing:
                    print(f"[SKIP] Device {udid} already in {devices_yaml_path}")
                else:
                    with open(devices_yaml_path, "a", encoding="utf-8") as f:
                        f.write(yaml_entry)
                    print(f"[GENERATED] YAML entry appended to {devices_yaml_path}")
            else:
                with open(devices_yaml_path, "w", encoding="utf-8") as f:
                    f.write("# Device configurations for local execution\ndevices:\n")
                    f.write(yaml_entry)
                print(f"[CREATED] {devices_yaml_path} with device entry")

        # --- Generate environment config ---
        dev_yaml_path = CONFIG_ENV_DIR / "dev.yaml"
        if dev_yaml_path.exists():
            print(f"[INFO] Update {dev_yaml_path} manually to set udid.")
            print(f"       Set 'udid' to your device's UDID for automated runs.")

        print()
        print("[DONE] Configuration files generated successfully!")
        print()
        print("To run tests with this device:")
        env_var = all_caps[0]["appium:udid"] if all_caps else "<udid>"
        print(f"   export UDID={env_var}")
        print(f"   python -m pytest tests/ -m smoke -v")
        print()
        print("Or set in config/environment/dev.yaml:")
        print(f"   device.udid: {env_var}")

    # Print quick test command
    print()
    print("=" * 60)
    print("  QUICK START")
    print("=" * 60)
    print()
    print("  Step 1: Start Appium server")
    print("    appium --address 0.0.0.0 --port 4723")
    print()
    print("  Step 2: Run tests with your device")
    print(f"    cd {PROJECT_ROOT}")
    print("    python -m pytest tests/ -m smoke -v")
    print()


if __name__ == "__main__":
    main()
