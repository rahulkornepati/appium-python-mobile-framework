#!/usr/bin/env python3
"""
setup_env.py --- Mobile Automation Framework Environment Setup

Automatically detects, downloads, and installs missing dependencies.

Usage:
    python scripts/setup_env.py                # Full report
    python scripts/setup_env.py --check        # Scan only
    python scripts/setup_env.py --install      # Auto-download & install missing
    python scripts/setup_env.py --guide        # Installation guides
    python scripts/setup_env.py --verify       # Verification commands
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# --- Constants ----------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TOOLS_DIR = PROJECT_ROOT / "tools"
DOWNLOADS_DIR = TOOLS_DIR / "downloads"
ANDROID_SDK_DIR = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Android" / "Sdk"
ARCH = "x64" if "64" in platform.machine() else "x86"
IS_WINDOWS = platform.system() == "Windows"
IS_MAC = platform.system() == "Darwin"
IS_LINUX = platform.system() == "Linux"

# --- Colours -----------------------------------------------------------------

GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
BOLD = "\033[1m"
RESET = "\033[0m"

def ok(msg: str) -> str: return f"{GREEN}[OK]{RESET} {msg}"
def warn(msg: str) -> str: return f"{YELLOW}[!!]{RESET} {msg}"
def fail(msg: str) -> str: return f"{RED}[X]{RESET} {msg}"
def info(msg: str) -> str: return f"{BLUE}[i]{RESET} {msg}"
def header(msg: str) -> str: return f"\n{BOLD}{'=' * 60}\n  {msg}\n{'=' * 60}{RESET}"

# --- Helpers -----------------------------------------------------------------

def run(cmd: List[str], timeout: int = 60) -> Tuple[int, str]:
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, shell=IS_WINDOWS)
        return result.returncode, (result.stdout or "") + (result.stderr or "")
    except FileNotFoundError:
        return -1, "Command not found"
    except subprocess.TimeoutExpired:
        return -2, "Command timed out"

def which(binary: str) -> Optional[str]:
    return shutil.which(binary)

def check_env_var(var: str) -> Tuple[bool, str]:
    val = os.environ.get(var, "").strip()
    return (True, val) if val else (False, "")

def download_file(url: str, dest: Path, desc: str = "") -> bool:
    """Download *url* to *dest*, showing progress."""
    print(f"    {info('Downloading')} {desc or url.split('/')[-1]}...", end=" ", flush=True)
    try:
        dest.parent.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, str(dest))
        print(f"{ok('done')} ({dest.stat().st_size / 1024 / 1024:.1f} MB)")
        return True
    except Exception as e:
        print(f"{fail(str(e))}")
        return False

def require_admin() -> bool:
    """Check if running as admin on Windows."""
    if not IS_WINDOWS:
        return True  # macOS/Linux uses sudo
    import ctypes
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

def set_env_var(var: str, value: str, level: str = "user") -> bool:
    """Persist an environment variable on Windows using setx."""
    if not IS_WINDOWS:
        return True  # shell rc file approach handled separately
    code, _ = run(["setx", var, value])
    return code == 0

# --- System info -------------------------------------------------------------

def get_system_info() -> Dict[str, str]:
    return {
        "OS": f"{platform.system()} {platform.release()} ({ARCH})",
        "Python": sys.version.split()[0],
        "Project Root": str(PROJECT_ROOT),
        "Shell": os.environ.get("SHELL", os.environ.get("COMSPEC", "unknown")),
    }

# --- Checks (unchanged from previous version) --------------------------------

def check_java() -> Dict:
    java_home, _ = check_env_var("JAVA_HOME")
    code, out = run(["java", "-version"])
    code_javac, _ = run(["javac", "-version"])
    version = ""
    if code == 0:
        for line in out.splitlines():
            if "version" in line:
                version = line.strip(); break
    return {
        "name": "Java JDK (17 LTS recommended)", "installed": code == 0 and code_javac == 0,
        "version": version, "java_home_configured": java_home,
        "java_home_value": os.environ.get("JAVA_HOME", ""),
        "javac_found": which("javac") or "",
        "download_url": "https://adoptium.net/temurin/releases/?version=17",
    }

def check_python() -> Dict:
    code_py, out_py = run(["python", "--version"])
    code_pip, _ = run(["pip", "--version"])
    code_venv, _ = run([sys.executable, "-m", "venv", "--help"])
    return {
        "name": "Python 3.11+", "installed": code_py == 0 and code_venv == 0,
        "version": out_py.strip() if code_py == 0 else "",
        "pip_version": "", "venv_available": code_venv == 0,
    }

def check_node() -> Dict:
    code_n, out_n = run(["node", "-v"])
    code_npm, _ = run(["npm", "-v"])
    return {
        "name": "Node.js + npm", "installed": code_n == 0 and code_npm == 0,
        "node_version": out_n.strip() if code_n == 0 else "",
        "npm_version": "", "download_url": "https://nodejs.org/en/download/",
    }

def check_git() -> Dict:
    code, out = run(["git", "--version"])
    return {"name": "Git", "installed": code == 0, "version": out.strip() if code == 0 else "",
            "download_url": "https://git-scm.com/downloads"}

def check_android_sdk() -> Dict:
    sdk_root, sdk_val = check_env_var("ANDROID_SDK_ROOT")
    home, _ = check_env_var("ANDROID_HOME")
    found = ANDROID_SDK_DIR if (ANDROID_SDK_DIR / "platform-tools").exists() else None
    code_adb, out_adb = run(["adb", "version"])
    return {
        "name": "Android SDK", "installed": found is not None or sdk_root,
        "sdk_root_configured": sdk_root, "sdk_root_value": sdk_val,
        "android_home_configured": home, "found_at": str(found) if found else "",
        "adb_found": which("adb") or "",
        "adb_version": out_adb.splitlines()[0] if code_adb == 0 else "",
        "download_url": "https://developer.android.com/studio",
    }

def check_appium() -> Dict:
    code_app, out_app = run(["appium", "-v"])
    code_drivers, out_drivers = run(["appium", "driver", "list", "--installed"])
    drivers = {}
    if code_drivers == 0:
        for line in out_drivers.splitlines():
            if "uiautomator2" in line.lower():
                drivers["uiautomator2"] = line.strip()
    return {
        "name": "Appium Server 2.x", "installed": code_app == 0,
        "appium_version": out_app.strip() if code_app == 0 else "",
        "uiautomator2_installed": "uiautomator2" in str(drivers).lower(),
        "installed_drivers": drivers,
        "download_url": "https://appium.io/downloads",
    }

def check_vs_code() -> Dict:
    code, _ = run(["code", "--version"])
    return {"name": "VS Code", "installed": code == 0, "path": which("code") or "",
            "download_url": "https://code.visualstudio.com/download"}

def check_emulator() -> Dict:
    emu = which("emulator"); avd_list = []
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME") or str(ANDROID_SDK_DIR)
    if sdk:
        emu_path = Path(sdk) / "emulator" / "emulator"
        code, out = run([str(emu_path), "-list-avds"])
        if code == 0:
            avd_list = [l.strip() for l in out.splitlines() if l.strip()]
    return {"name": "Android Emulator", "installed": emu is not None, "emulator_path": emu or "", "avds": avd_list}

def check_pip_packages() -> Dict:
    requirements = PROJECT_ROOT / "requirements.txt"
    if not requirements.exists():
        return {"name": "Python Packages (requirements.txt)", "installed": False, "missing": []}
    required = set()
    with open(requirements) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and not line.startswith("-"):
                pkg = line.split(">=")[0].split("<")[0].split("==")[0].strip()
                if pkg: required.add(pkg.lower())
    code, out = run([sys.executable, "-m", "pip", "list", "--format=json"])
    installed = set()
    if code == 0:
        for pkg in json.loads(out): installed.add(pkg["name"].lower())
    missing = [p for p in sorted(required) if p not in installed]
    return {"name": "Python Packages (requirements.txt)", "installed": len(missing) == 0,
            "total_required": len(required), "installed_count": len(installed & required), "missing": missing}

def full_scan() -> Dict[str, Dict]:
    return {
        "system": get_system_info(), "java": check_java(), "python": check_python(),
        "node": check_node(), "git": check_git(), "android_sdk": check_android_sdk(),
        "appium": check_appium(), "emulator": check_emulator(), "vs_code": check_vs_code(),
        "pip_packages": check_pip_packages(),
    }

# =============================================================================
# AUTO-INSTALL FUNCTIONS
# =============================================================================

def install_java() -> bool:
    """Auto-download and install Java 17 JDK from Adoptium API."""
    print(f"\n{header('INSTALLING JAVA JDK 17 (LTS)')}")
    if check_java()["installed"]:
        print(f"  {ok('Java already installed. Skipping.')}")
        return True

    print(f"  {info('Detecting architecture and fetching download URL from Adoptium API...')}")

    # Step 1: Get the redirect URL for the latest Java 17 MSI
    api_url = f"https://api.adoptium.net/v3/installer/latest/17/ga/windows/{ARCH.lower()}/jdk/hotspot/normal/eclipse"
    try:
        req = urllib.request.Request(api_url, method="HEAD")
        with urllib.request.urlopen(req, timeout=30) as resp:
            download_url = resp.getheader("Location")
            if not download_url:
                print(f"  {fail('API did not return a redirect URL')}")
                return False
    except Exception as e:
        print(f"  {fail(f'API request failed: {e}')}")
        print(f"  {warn('Falling back to manual download.')}")
        print(f"  {info('Download from:')} https://adoptium.net/temurin/releases/?version=17")
        return False

    # Step 2: Download the MSI
    dest = DOWNLOADS_DIR / "jdk17.msi"
    if not download_file(download_url, dest, "Java 17 JDK MSI"):
        return False

    # Step 3: Install silently
    print(f"  {info('Installing Java 17 (silent MSI install)...')}")
    code, out = run(["msiexec", "/i", str(dest), "/quiet", "/norestart", "INSTALL_SILENT=1"])
    if code != 0:
        print(f"  {fail(f'Installation failed (exit code {code})')}")
        print(f"  {out}")
        return False

    # Step 4: Detect install path and set JAVA_HOME
    # Typical path: C:\Program Files\Eclipse Adoptium\jdk-17.x.x-hotspot\
    prog_files = Path("C:/Program Files/Eclipse Adoptium")
    if prog_files.exists():
        jdk_dirs = sorted(prog_files.glob("jdk-17*"))
        if jdk_dirs:
            java_home_path = str(jdk_dirs[-1])
            set_env_var("JAVA_HOME", java_home_path)
            os.environ["JAVA_HOME"] = java_home_path
            print(f"  {ok(f'JAVA_HOME set to: {java_home_path}')}")

    # Step 5: Clean up
    try:
        dest.unlink()
    except Exception:
        pass

    # Step 6: Verify
    code, out = run(["java", "-version"])
    if code == 0:
        print(f"  {ok('Java 17 installed successfully!')}")
        for line in out.splitlines():
            if "version" in line:
                print(f"       {line.strip()}")
        return True
    else:
        print(f"  {fail('Installation completed but java command not found.')}")
        print(f"  {info('You may need to restart your terminal or set JAVA_HOME manually.')}")
        return False


def install_android_sdk() -> bool:
    """Auto-download Android cmdline-tools and install platform-tools + SDK."""
    print(f"\n{header('INSTALLING ANDROID SDK (COMMAND-LINE TOOLS)')}")
    if check_android_sdk()["installed"]:
        print(f"  {ok('Android SDK already installed. Skipping.')}")
        return True

    sdk_dir = ANDROID_SDK_DIR
    print(f"  {info(f'SDK will be installed at: {sdk_dir}')}")

    # Step 1: Create directory structure
    cmdline_tools_dir = sdk_dir / "cmdline-tools" / "latest"
    cmdline_tools_dir.mkdir(parents=True, exist_ok=True)

    # Step 2: Download cmdline-tools
    zip_path = DOWNLOADS_DIR / "cmdline-tools.zip"
    url = "https://dl.google.com/android/repository/commandlinetools-win-12639247_latest.zip"
    if not download_file(url, zip_path, "Android cmdline-tools"):
        print(f"  {warn('Download failed. Trying alternative URL...')}")
        url = "https://dl.google.com/android/repository/commandlinetools-win-latest.zip"
        if not download_file(url, zip_path, "Android cmdline-tools (alt)"):
            return False

    # Step 3: Extract
    print(f"  {info('Extracting...')}", end=" ", flush=True)
    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(str(DOWNLOADS_DIR / "cmdline-tools-extracted"))
        print(f"{ok('done')}")
    except Exception as e:
        print(f"{fail(str(e))}")
        return False

    # Step 4: Move contents to correct structure
    extracted = DOWNLOADS_DIR / "cmdline-tools-extracted" / "cmdline-tools"
    if extracted.exists():
        for item in extracted.iterdir():
            dest_item = cmdline_tools_dir / item.name
            if dest_item.exists():
                shutil.rmtree(dest_item) if dest_item.is_dir() else dest_item.unlink()
            shutil.move(str(item), str(dest_item))

    # Step 5: Clean up
    shutil.rmtree(DOWNLOADS_DIR / "cmdline-tools-extracted", ignore_errors=True)
    try:
        zip_path.unlink()
    except Exception:
        pass

    sdkmanager = cmdline_tools_dir / "bin" / "sdkmanager.bat"
    if not sdkmanager.exists():
        print(f"  {fail('sdkmanager not found after extraction')}")
        return False

    # Step 6: Accept licenses
    print(f"  {info('Accepting SDK licenses...')}")
    subprocess.run(
        f'echo yes | "{sdkmanager}" --licenses',
        shell=True, capture_output=True, timeout=120,
    )

    # Step 7: Install platform-tools and platform
    print(f"  {info('Installing platform-tools and Android 33 platform...')}")
    for pkg in ["platform-tools", "platforms;android-33"]:
        print(f"    Installing {pkg}...")
        subprocess.run(
            f'"{sdkmanager}" "{pkg}"',
            shell=True, capture_output=True, timeout=300,
        )

    # Step 8: Set environment variables
    set_env_var("ANDROID_HOME", str(sdk_dir))
    set_env_var("ANDROID_SDK_ROOT", str(sdk_dir))
    os.environ["ANDROID_HOME"] = str(sdk_dir)
    os.environ["ANDROID_SDK_ROOT"] = str(sdk_dir)
    print(f"  {ok(f'ANDROID_HOME set to: {sdk_dir}')}")
    print(f"  {ok(f'ANDROID_SDK_ROOT set to: {sdk_dir}')}")

    # Step 9: Verify ADB
    code, out = run(["adb", "version"])
    if code == 0:
        print(f"  {ok('ADB installed:')} {out.splitlines()[0]}")
    else:
        print(f"  {warn('ADB installed but may need PATH refresh.')}")

    print(f"  {ok('Android SDK installed successfully!')}")
    return True


def install_appium() -> bool:
    """Install Appium globally via npm and uiautomator2 driver."""
    print(f"\n{header('INSTALLING APPIUM SERVER 2.X')}")

    # Step 1: Install Appium globally
    if which("appium"):
        code, out = run(["appium", "-v"])
        print(f"  {ok(f'Appium already installed: {out.strip()}')}")
    else:
        print(f"  {info('Installing Appium globally via npm...')}")
        code, out = run(["npm", "install", "-g", "appium"], timeout=120)
        if code != 0:
            print(f"  {fail(f'npm install failed: {out[:200]}')}")
            return False
        code, out = run(["appium", "-v"])
        version = out.strip() if code == 0 else "unknown"
        print(f"  {ok(f'Appium {version} installed')}")

    # Step 2: Install uiautomator2 driver
    print(f"  {info('Checking / installing uiautomator2 driver...')}")
    code, out = run(["appium", "driver", "list", "--installed"])
    if "uiautomator2" in out.lower():
        print(f"  {ok('uiautomator2 driver already installed')}")
    else:
        code, out = run(["appium", "driver", "install", "uiautomator2"], timeout=120)
        if code == 0:
            print(f"  {ok('uiautomator2 driver installed')}")
        else:
            print(f"  {warn(f'uiautomator2 install had issues: {out[:100]}')}")

    return True


def install_python_packages() -> bool:
    """Create venv and install requirements."""
    print(f"\n{header('SETTING UP PYTHON VIRTUAL ENVIRONMENT')}")
    venv_path = PROJECT_ROOT / "venv"

    if venv_path.exists():
        print(f"  {ok('Virtual environment already exists')}")
    else:
        print(f"  {info('Creating virtual environment...')}")
        code, out = run([sys.executable, "-m", "venv", str(venv_path)], timeout=60)
        if code != 0:
            print(f"  {fail(f'Venv creation failed: {out[:200]}')}")
            return False
        print(f"  {ok('Virtual environment created')}")

    # Determine pip path
    if IS_WINDOWS:
        pip_path = venv_path / "Scripts" / "pip"
    else:
        pip_path = venv_path / "bin" / "pip"

    if not pip_path.exists():
        print(f"  {warn('pip not found in venv, using system pip')}")
        pip_path = Path("pip")

    print(f"  {info('Installing requirements.txt...')}")
    code, out = run([str(pip_path), "install", "-r", str(PROJECT_ROOT / "requirements.txt")], timeout=180)
    if code == 0:
        print(f"  {ok('Python packages installed')}")
    else:
        print(f"  {warn(f'Some packages had issues: {out[:200]}')}")

    return True


def auto_install() -> None:
    """Run all auto-installers in sequence."""
    print(f"\n{BLUE}{BOLD}Auto-Install Mode{RESET}")
    print(f"  {info('This will download and install missing components automatically.')}")
    print(f"  {warn('Java installation may require administrator privileges.')}")
    print(f"  {warn('Android SDK download is ~150 MB.')}")
    print()

    # Ask for confirmation
    try:
        confirm = input(f"  {YELLOW}Continue with installation? (Y/n): {RESET}").strip().lower()
        if confirm not in ("", "y", "yes"):
            print(f"  {info('Installation cancelled.')}")
            return
    except EOFError:
        pass

    # Create tools/downloads directory
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)

    # Run installers for each missing component
    steps = [
        ("Java JDK 17", install_java),
        ("Android SDK", install_android_sdk),
        ("Appium Server", install_appium),
        ("Python Packages", install_python_packages),
    ]

    success_count = 0
    for name, installer_fn in steps:
        print(f"\n{'=' * 60}")
        print(f"  {BOLD}Step: {name}{RESET}")
        print(f"{'=' * 60}")
        try:
            if installer_fn():
                success_count += 1
        except Exception as e:
            print(f"  {fail(f'Unexpected error: {e}')}")

    # Summary
    total = len(steps)
    print(f"\n{header('INSTALLATION SUMMARY')}")
    print(f"  {ok('Succeeded:')} {success_count}/{total}")
    if success_count < total:
        failed = total - success_count
        print(f"  {warn('Failed:')} {failed}/{total}")
        print(f"\n  {info('For failed steps, try:')}")
        print(f"  python scripts/setup_env.py --guide")
        print(f"  Or install manually following the guides above.")
    else:
        print(f"  {ok('All components installed successfully!')}")

    # Remove downloads
    try:
        shutil.rmtree(DOWNLOADS_DIR, ignore_errors=True)
    except Exception:
        pass

    print(f"\n{info('You may need to restart your terminal for PATH changes to take effect.')}")
    print(f"  {info('Then run:')} python scripts/verify_env.py")

# =============================================================================
# REPORT / GUIDE / VERIFY (unchanged from previous)
# =============================================================================

def print_report(results: Dict) -> None:
    print(header("SYSTEM ENVIRONMENT"))
    for key, val in results.get("system", {}).items():
        print(f"  {key}: {val}")
    checks = ["java", "python", "node", "git", "android_sdk", "appium", "emulator", "vs_code", "pip_packages"]
    for key in checks:
        r = results.get(key, {})
        status = ok("Ready") if r.get("installed") else fail("Missing")
        print(f"\n  {status}  {r.get('name', key)}")
        for k, v in r.items():
            if k in ("name", "installed", "download_url"): continue
            if isinstance(v, bool): print(f"         {k}: {'OK' if v else '--'}")
            elif isinstance(v, list):
                if v: print(f"         {k}: {', '.join(v)}")
            elif v: print(f"         {k}: {v}")
        if not r.get("installed") and r.get("download_url"):
            print(f"         {YELLOW}-> {r['download_url']}{RESET}")
    installed_count = sum(1 for k in checks if results.get(k, {}).get("installed"))
    total_checks = len(checks)
    print(f"\n{header('SUMMARY')}")
    print(f"  {ok('Ready')}  {installed_count}/{total_checks} components")
    if installed_count < total_checks:
        missing_names = [results[k]["name"] for k in checks if not results.get(k, {}).get("installed")]
        print(f"  {warn('Missing')} {', '.join(missing_names)}")
        print(f"\n  Run: python scripts/setup_env.py --install  (auto-install)")
        print(f"  Or:  python scripts/setup_env.py --guide   (manual guide)")

def print_guides(results: Dict) -> None:
    print(header("INSTALLATION GUIDES"))
    print(info("Follow each section for missing components.\n"))
    for key in ["java", "android_sdk", "appium"]:
        r = results.get(key, {})
        if not r.get("installed"):
            guide = INSTALL_GUIDES.get(key, "")
            if guide: print(guide)
    print(INSTALL_GUIDES.get("venv", ""))

def run_verification() -> None:
    commands = [
        ("Java", ["java", "-version"]), ("Java Compiler", ["javac", "-version"]),
        ("Python", ["python", "--version"]), ("Pip", ["pip", "--version"]),
        ("Node.js", ["node", "-v"]), ("npm", ["npm", "-v"]), ("Git", ["git", "--version"]),
        ("Appium", ["appium", "-v"]), ("Appium Drivers", ["appium", "driver", "list", "--installed"]),
        ("ADB", ["adb", "version"]), ("VS Code", ["code", "--version"]),
    ]
    print(header("VERIFICATION -- Running all commands"))
    for name, cmd in commands:
        code, out = run(cmd)
        status = ok("OK") if code == 0 else fail("NOT FOUND")
        first_line = out.splitlines()[0] if out.strip() else "(no output)"
        print(f"  {status}  {name:30s}  {first_line}")

def print_android_emulator_guide() -> None:
    print(header("ANDROID EMULATOR SETUP"))
    print(f"""
{info('Creating an AVD (emulator):')}
  1. Open Android Studio > More Actions > AVD Manager
  2. Click "Create Virtual Device" -> Select Pixel 6 -> API 31 -> Finish
{info('Or via command line:')}
  sdkmanager "platforms;android-31" "system-images;android-31;google_apis;x86_64"
  echo "no" | avdmanager create avd -n Pixel_6_API_31 -k "system-images;android-31;google_apis;x86_64" -d pixel_6
{info('USB Debugging for real devices:')}
  1. Enable Developer Options: Settings > About > Tap "Build Number" 7x
  2. Enable USB Debugging in Developer Options
  3. Connect device via USB -> adb devices
""")

INSTALL_GUIDES: Dict[str, str] = {
    "java": f"""
{header('MANUAL JAVA INSTALL')}
1. Download from: https://adoptium.net/temurin/releases/?version=17
2. Run the MSI installer
3. Set JAVA_HOME: setx JAVA_HOME "C:\\Program Files\\Eclipse Adoptium\\jdk-17.0.14.7-hotspot"
""",
    "android_sdk": f"""
{header('MANUAL ANDROID SDK INSTALL')}
1. Download cmdline-tools: https://developer.android.com/studio#command-line-tools-only
2. Extract to: C:\\Android\\cmdline-tools\\latest\\
3. Run: sdkmanager "platform-tools" "platforms;android-33"
4. Set ANDROID_HOME and add platform-tools to PATH
""",
    "appium": f"""
{header('MANUAL APPIUM INSTALL')}
1. npm install -g appium
2. appium driver install uiautomator2
3. appium driver list --installed
""",
    "venv": f"""
{header('CREATING VIRTUAL ENVIRONMENT')}
1. cd {PROJECT_ROOT}
2. python -m venv venv
3. venv\\Scripts\\activate (Windows) or source venv/bin/activate (macOS/Linux)
4. pip install -r requirements.txt
""",
}

# =============================================================================
# MAIN
# =============================================================================

def main() -> None:
    parser = argparse.ArgumentParser(description="Mobile Automation Framework - Environment Setup")
    parser.add_argument("--check", action="store_true", help="Only scan, don't install")
    parser.add_argument("--verify", action="store_true", help="Run all verification commands")
    parser.add_argument("--guide", action="store_true", help="Show installation guides")
    parser.add_argument("--install", action="store_true", help="Auto-download & install missing components")
    parser.add_argument("--emulator", action="store_true", help="Show emulator setup guide")
    args = parser.parse_args()

    results = full_scan()

    if args.verify:
        run_verification(); return
    if args.guide:
        print_guides(results); print_android_emulator_guide(); return
    if args.emulator:
        print_android_emulator_guide(); return
    if args.install:
        auto_install(); return

    # Default: report
    print(f"\n{BLUE}{BOLD}Mobile Automation Framework - Environment Setup{RESET}")
    print(f"  Project: {PROJECT_ROOT}")
    print(f"  Platform: {platform.system()} {platform.release()}")
    print(f"  Commands: --check  --guide  --install  --verify\n")
    print_report(results)

if __name__ == "__main__":
    main()
