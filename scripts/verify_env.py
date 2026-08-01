#!/usr/bin/env python3
"""
verify_env.py -- Verify all Mobile Automation Framework dependencies.

Runs each diagnostic command and reports pass/fail status.

Usage:
    python scripts/verify_env.py
"""

import os
import subprocess
import sys
from pathlib import Path
from typing import List, Tuple

GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
BOLD = "\033[1m"
RESET = "\033[0m"

FAILURES: List[str] = []


def run(cmd: List[str], timeout: int = 15) -> Tuple[int, str]:
    """Run a command, return (exit_code, output)."""
    try:
        r = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            shell=True,
        )
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return -1, str(e)


def check(name: str, cmd: List[str], hint: str = "") -> None:
    """Run *cmd*, print pass/fail, collect failures."""
    label = f"{name:35s}"
    code, out = run(cmd)
    first_line = out.strip().splitlines()[0] if out.strip() else "(no output)"

    if code == 0:
        print(f"  {GREEN}[OK]{RESET}  {label}  {first_line}")
    else:
        print(f"  {RED}[X]{RESET}  {label}  {RED}NOT FOUND{RESET}")
        FAILURES.append(f"{name}: not found on PATH")
        if hint:
            print(f"       {YELLOW}{hint}{RESET}")


def check_env(var: str) -> None:
    """Check environment variable is set."""
    val = os.environ.get(var, "").strip()
    label = f"{var:35s}"
    if val:
        print(f"  {GREEN}[OK]{RESET}  {label}  {val}")
    else:
        print(f"  {RED}[X]{RESET}  {label}  {RED}NOT SET{RESET}")
        FAILURES.append(f"{var}: environment variable not set")


def check_adb_devices() -> None:
    """List connected Android devices."""
    code, out = run(["adb", "devices", "-l"])
    label = f"{'adb devices':35s}"
    if code == 0:
        lines = [l.strip() for l in out.splitlines() if l.strip()]
        lines = [l for l in lines if l and "List of devices" not in l]
        if lines:
            print(f"  {GREEN}[OK]{RESET}  {label}  {len(lines)} device(s) connected")
            for d in lines:
                print(f"       {d}")
        else:
            print(f"  {YELLOW}[!!]{RESET}  {label}  No devices connected")
    else:
        print(f"  {RED}[X]{RESET}  {label}  ADB not available")


def check_appium_drivers() -> None:
    """List installed Appium drivers."""
    code, out = run(["appium", "driver", "list", "--installed"])
    label = f"{'appium drivers':35s}"
    if code == 0:
        print(f"  {GREEN}[OK]{RESET}  {label}")
        for line in out.splitlines():
            if line.strip():
                print(f"       {line.strip()}")
    else:
        print(f"  {RED}[X]{RESET}  {label}  {RED}NOT FOUND{RESET}")


def check_avds() -> None:
    """List available Android virtual devices."""
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME") or ""
    label = f"{'AVDs (emulators)':35s}"
    if sdk:
        emu_path = str(Path(sdk) / "emulator" / "emulator")
        code, out = run([emu_path, "-list-avds"])
        if code == 0:
            avds = [l.strip() for l in out.splitlines() if l.strip()]
            if avds:
                print(f"  {GREEN}[OK]{RESET}  {label}  {', '.join(avds)}")
            else:
                print(f"  {YELLOW}[!!]{RESET}  {label}  No AVDs created yet")
        else:
            print(f"  {YELLOW}[!!]{RESET}  {label}  Could not list AVDs")
    else:
        print(f"  {YELLOW}[!!]{RESET}  {label}  ANDROID_HOME not set")


def check_emulator_running() -> None:
    """Check if an emulator is running via ADB."""
    code, out = run(["adb", "shell", "getprop", "sys.boot_completed"])
    label = f"{'emulator running':35s}"
    if code == 0 and out.strip() == "1":
        print(f"  {GREEN}[OK]{RESET}  {label}  Yes (boot completed)")
    elif code == 0 and out.strip():
        print(f"  {YELLOW}[!!]{RESET}  {label}  Device detected, boot incomplete")
    else:
        print(f"  {YELLOW}[!!]{RESET}  {label}  No emulator detected")


def check_pip_packages(filter_str: str) -> None:
    """Check installed pip packages matching filter."""
    code, out = run(["pip", "list", "--format=columns"])
    label = f"{'pip (' + filter_str + ')':35s}"
    if code == 0:
        matching = [l for l in out.splitlines() if filter_str.lower() in l.lower()]
        if matching:
            for m in matching:
                print(f"  {GREEN}[OK]{RESET}  {label}  {m.strip()}")
        else:
            print(f"  {YELLOW}[!!]{RESET}  {label}  Not installed")
    else:
        print(f"  {RED}[X]{RESET}  {label}  pip not available")


def main() -> None:
    print(f"\n{BOLD}Mobile Automation Framework - Environment Verification{RESET}\n")

    # --- Core languages & tools ---------------------------------------------
    print(f"{BOLD}--- Core Languages & Tools ------------------------------{RESET}")
    check("java -version", ["java", "-version"], "Install Java 17 from https://adoptium.net")
    check("javac -version", ["javac", "-version"], "Install JDK (not just JRE)")
    check("python --version", ["python", "--version"])
    check("pip --version", ["pip", "--version"])
    check("node -v", ["node", "-v"])
    check("npm -v", ["npm", "-v"])
    check("git --version", ["git", "--version"])

    # --- Environment variables ----------------------------------------------
    print(f"\n{BOLD}--- Environment Variables -------------------------------{RESET}")
    check_env("JAVA_HOME")
    check_env("ANDROID_HOME")
    check_env("ANDROID_SDK_ROOT")

    # --- Android SDK & ADB --------------------------------------------------
    print(f"\n{BOLD}--- Android SDK & ADB -----------------------------------{RESET}")
    check("adb version", ["adb", "version"], "Add platform-tools to PATH")
    check_adb_devices()
    check_avds()
    check_emulator_running()

    # --- Appium -------------------------------------------------------------
    print(f"\n{BOLD}--- Appium Server ---------------------------------------{RESET}")
    check("appium -v", ["appium", "-v"], "npm install -g appium")
    check_appium_drivers()

    # --- IDE ----------------------------------------------------------------
    print(f"\n{BOLD}--- IDEs -------------------------------------------------{RESET}")
    check("code --version", ["code", "--version"], "Install from https://code.visualstudio.com")

    # --- Virtual Environment ------------------------------------------------
    print(f"\n{BOLD}--- Python Virtual Environment ---------------------------{RESET}")
    venv_path = Path(__file__).resolve().parent.parent / "venv"
    if venv_path.exists():
        print(f"  {GREEN}[OK]{RESET}  {'venv':35s}  Found at {venv_path}")
    else:
        print(f"  {YELLOW}[!!]{RESET}  {'venv':35s}  Not created - run: python -m venv venv")
        FAILURES.append("venv: not created")

    # --- Python packages ----------------------------------------------------
    print(f"\n{BOLD}--- Python Packages --------------------------------------{RESET}")
    check_pip_packages("Appium")
    check_pip_packages("pytest")

    # --- Summary ------------------------------------------------------------
    print(f"\n{'=' * 60}")
    if FAILURES:
        print(f"  {RED}{len(FAILURES)} issue(s) detected:{RESET}")
        for f in FAILURES:
            print(f"    {RED}[X]{RESET}  {f}")
        print(f"\n  {YELLOW}Fix the issues above, then re-run this script.{RESET}")
        sys.exit(1)
    else:
        print(f"  {GREEN}{BOLD}All checks passed! Environment is ready.{RESET}")
        sys.exit(0)


if __name__ == "__main__":
    main()
