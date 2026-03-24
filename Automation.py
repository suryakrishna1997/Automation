"""
=============================================================
  Infotainment Bench Controller — ADB App Launcher & Control
  Author  : Surya | KPIT Technologies
  Target  : Honda HU (USB/Serial ADB)
  Features: Auto device detection, Timestamped log folders
=============================================================
"""

import subprocess
import os
import sys
import time
from datetime import datetime

# ─────────────────────────────────────────────
#  CONFIGURATION — Edit as needed
# ─────────────────────────────────────────────

LOG_BASE_DIR = "bench_logs"   # Root folder for all log sessions

# App registry — Add your Honda HU packages here
APPS = {
    "1": {
        "name": "Media / Audio",
        "package": "com.android.music",
        "activity": ".MusicBrowserActivity",
    },
    "2": {
        "name": "Phone / HFP",
        "package": "com.android.dialer",
        "activity": ".DialtactsActivity",
    },
    "3": {
        "name": "Navigation",
        "package": "com.google.android.apps.maps",
        "activity": ".MapsActivity",
    },
    "4": {
        "name": "Android Auto",
        "package": "com.google.android.projection.gearhead",
        "activity": ".CarActivity",
    },
    "5": {
        "name": "Settings",
        "package": "com.android.settings",
        "activity": ".Settings",
    },
    "6": {
        "name": "Bluetooth Settings",
        "package": "com.android.settings",
        "activity": ".bluetooth.BluetoothSettings",
    },
}

# ─────────────────────────────────────────────
#  UTILITIES
# ─────────────────────────────────────────────

def run_adb(cmd, device_serial=None):
    """Execute an ADB command. Returns (stdout, stderr, returncode)."""
    prefix = ["adb"]
    if device_serial:
        prefix += ["-s", device_serial]
    full_cmd = prefix + cmd.split()
    result = subprocess.run(full_cmd, capture_output=True, text=True)
    return result.stdout.strip(), result.stderr.strip(), result.returncode


def banner():
    print("\n" + "=" * 58)
    print("   INFOTAINMENT BENCH CONTROLLER")
    print("   Honda HU | ADB via USB")
    print("=" * 58)


def make_log_dir():
    """Create a timestamped log directory for this session."""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_dir = os.path.join(LOG_BASE_DIR, f"session_{ts}")
    os.makedirs(log_dir, exist_ok=True)
    print(f"[LOG] Session folder: {log_dir}")
    return log_dir


def write_log(log_dir, filename, content):
    """Write content to a file in the session log folder."""
    path = os.path.join(log_dir, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)
    print(f"[LOG] Saved → {path}")

# ─────────────────────────────────────────────
#  DEVICE DETECTION
# ─────────────────────────────────────────────

def detect_devices():
    """Auto-detect all ADB-connected USB devices."""
    stdout, _, _ = run_adb("devices")
    lines = stdout.splitlines()
    devices = []
    for line in lines[1:]:  # Skip header
        if line.strip() and "\t" in line:
            serial, state = line.split("\t")
            devices.append({"serial": serial.strip(), "state": state.strip()})
    return devices


def select_device():
    """Prompt user to pick a device if multiple are found."""
    print("\n[ADB] Scanning for USB devices...")
    devices = detect_devices()

    if not devices:
        print("[ERROR] No ADB devices found.")
        print("        → Check USB cable, enable ADB in HU Dev Options.")
        sys.exit(1)

    online = [d for d in devices if d["state"] == "device"]

    if not online:
        print("[ERROR] Device(s) found but not authorized/online:")
        for d in devices:
            print(f"        {d['serial']}  [{d['state']}]")
        sys.exit(1)

    if len(online) == 1:
        dev = online[0]["serial"]
        print(f"[ADB] Device detected: {dev}")
        return dev

    # Multiple devices — let user pick
    print("\n[ADB] Multiple devices found:")
    for i, d in enumerate(online, 1):
        print(f"  {i}. {d['serial']}")
    while True:
        choice = input("Select device number: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(online):
            return online[int(choice) - 1]["serial"]
        print("    Invalid choice, try again.")

# ─────────────────────────────────────────────
#  DEVICE INFO
# ─────────────────────────────────────────────

def get_device_info(serial):
    """Fetch basic HU device info and return as dict."""
    props = {
        "Model":       "ro.product.model",
        "Android Ver": "ro.build.version.release",
        "Build ID":    "ro.build.id",
        "Brand":       "ro.product.brand",
    }
    info = {}
    for label, prop in props.items():
        out, _, _ = run_adb(f"shell getprop {prop}", serial)
        info[label] = out if out else "N/A"
    return info


def print_device_info(info):
    print("\n[HU INFO]")
    for k, v in info.items():
        print(f"  {k:<14}: {v}")

# ─────────────────────────────────────────────
#  APP CONTROL
# ─────────────────────────────────────────────

def launch_app(serial, package, activity):
    """Launch an app via am start."""
    component = f"{package}/{activity}"
    print(f"\n[LAUNCH] Starting {component} ...")
    out, err, code = run_adb(f"shell am start -n {component}", serial)
    if code == 0:
        print(f"[OK] Launched successfully.")
    else:
        print(f"[ERROR] Launch failed:\n  {err}")
    return out


def force_stop_app(serial, package):
    """Force-stop an app."""
    print(f"\n[STOP] Force stopping {package} ...")
    run_adb(f"shell am force-stop {package}", serial)
    print(f"[OK] Stopped.")


def clear_app_data(serial, package):
    """Clear app data (cache + storage)."""
    print(f"\n[CLEAR] Clearing data for {package} ...")
    out, err, _ = run_adb(f"shell pm clear {package}", serial)
    print(f"[OK] {out or err}")


def list_installed_packages(serial):
    """List all installed packages on the HU."""
    print("\n[PACKAGES] Fetching installed packages ...")
    out, _, _ = run_adb("shell pm list packages", serial)
    packages = sorted([line.replace("package:", "") for line in out.splitlines()])
    return packages

# ─────────────────────────────────────────────
#  LOG COLLECTION
# ─────────────────────────────────────────────

def collect_logcat(serial, log_dir, tag_filter=None, duration=5):
    """Collect logcat for `duration` seconds and save to log_dir."""
    run_adb("logcat -c", serial)  # Clear buffer first
    print(f"\n[LOGCAT] Collecting for {duration}s ...")
    time.sleep(duration)
    cmd = "logcat -d"
    if tag_filter:
        cmd += f" -s {tag_filter}"
    out, _, _ = run_adb(cmd, serial)
    ts = datetime.now().strftime("%H%M%S")
    fname = f"logcat_{ts}.txt"
    write_log(log_dir, fname, out)


def collect_bugreport(serial, log_dir):
    """Pull a bugreport zip from the device."""
    print("\n[BUGREPORT] Generating bugreport (may take ~30s) ...")
    ts = datetime.now().strftime("%H%M%S")
    out_path = os.path.join(log_dir, f"bugreport_{ts}.zip")
    cmd = ["adb", "-s", serial, "bugreport", out_path]
    subprocess.run(cmd)
    print(f"[OK] Saved → {out_path}")


def capture_screenshot(serial, log_dir):
    """Capture HU screen and pull to log_dir."""
    ts = datetime.now().strftime("%H%M%S")
    remote = f"/sdcard/bench_screenshot_{ts}.png"
    local = os.path.join(log_dir, f"screenshot_{ts}.png")
    run_adb(f"shell screencap -p {remote}", serial)
    run_adb(f"pull {remote} {local}", serial)
    run_adb(f"shell rm {remote}", serial)
    print(f"[OK] Screenshot → {local}")

# ─────────────────────────────────────────────
#  MENU
# ─────────────────────────────────────────────

def app_menu(serial, log_dir):
    while True:
        print("\n── App Launcher ─────────────────────────")
        for key, app in APPS.items():
            print(f"  {key}. {app['name']}")
        print("  0. Back to main menu")
        choice = input("Select app to launch: ").strip()

        if choice == "0":
            break
        elif choice in APPS:
            app = APPS[choice]
            launch_app(serial, app["package"], app["activity"])
            time.sleep(1)
            capture_screenshot(serial, log_dir)
        else:
            print("  Invalid choice.")


def main_menu(serial, log_dir):
    while True:
        print("\n── Main Menu ────────────────────────────")
        print("  1. Launch / Control App")
        print("  2. Force Stop an App")
        print("  3. Clear App Data")
        print("  4. Collect Logcat (10s)")
        print("  5. Capture Screenshot")
        print("  6. List Installed Packages")
        print("  7. Collect Bugreport")
        print("  0. Exit")
        print("-" * 42)
        choice = input("Enter choice: ").strip()

        if choice == "0":
            print("\n[EXIT] Session ended. Logs saved in:", log_dir)
            break

        elif choice == "1":
            app_menu(serial, log_dir)

        elif choice == "2":
            pkg = input("Enter package name to stop: ").strip()
            if pkg:
                force_stop_app(serial, pkg)

        elif choice == "3":
            pkg = input("Enter package name to clear: ").strip()
            if pkg:
                clear_app_data(serial, pkg)

        elif choice == "4":
            tag = input("Tag filter (leave blank for all): ").strip() or None
            collect_logcat(serial, log_dir, tag_filter=tag, duration=10)

        elif choice == "5":
            capture_screenshot(serial, log_dir)

        elif choice == "6":
            packages = list_installed_packages(serial)
            print(f"\n  Found {len(packages)} packages:")
            for p in packages:
                print(f"    {p}")
            ts = datetime.now().strftime("%H%M%S")
            write_log(log_dir, f"packages_{ts}.txt", "\n".join(packages))

        elif choice == "7":
            collect_bugreport(serial, log_dir)

        else:
            print("  Invalid choice, try again.")

# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────

if __name__ == "__main__":
    banner()
    serial = select_device()
    info = get_device_info(serial)
    print_device_info(info)
    log_dir = make_log_dir()

    # Log device info for session reference
    info_txt = "\n".join([f"{k}: {v}" for k, v in info.items()])
    write_log(log_dir, "device_info.txt", info_txt)

    main_menu(serial, log_dir)
