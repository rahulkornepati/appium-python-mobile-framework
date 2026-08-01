"""
ADB Utility - Reusable ADB command wrapper for device operations.

Provides a centralized, reusable interface for executing ADB commands
across the framework. All ADB interactions should go through this class
to ensure consistent error handling, logging, and timeout management.

Design:
  - Single responsibility: only ADB command execution and parsing
  - Dependency-injectable via ConfigReader for ADB path resolution
  - Thread-safe for parallel execution
  - All public methods return typed results with proper error handling
"""

import os
import subprocess
import threading
from typing import Any, Dict, List, Optional, Tuple

from config.config_reader import ConfigReader
from utils.logger import get_logger


class ADBError(Exception):
    """Raised when an ADB command fails."""


class ADBDeviceOfflineError(ADBError):
    """Raised when the targeted device is offline or unauthorized."""


class ADBTimeoutError(ADBError):
    """Raised when an ADB command times out."""


class ADBUtility:
    """Centralized ADB command executor.

    All ADB interactions should be routed through this class to ensure
    consistent error handling, logging, and timeout management.

    Usage::
        adb = ADBUtility()
        devices = adb.get_connected_devices()
        version = adb.get_device_property(udid, "ro.build.version.sdk")
    """

    def __init__(self, config: Optional[ConfigReader] = None) -> None:
        self._config = config or ConfigReader()
        self._logger = get_logger(__name__)
        self._adb_path = self._resolve_adb_path()

    # ------------------------------------------------------------------
    # Path Resolution
    # ------------------------------------------------------------------

    def _resolve_adb_path(self) -> str:
        """Resolve the ``adb`` executable path.

        Priority:
          1. Config value ``device.adb_path``
          2. ``EnvironmentManager.get_adb_path()`` (reads system env vars)
          3. Assume ``adb`` is on ``PATH``
        """
        config_path = self._config.get("device.adb_path", "")
        if config_path and os.path.isfile(config_path):
            return config_path

        # Use EnvironmentManager for SDK-aware resolution
        try:
            from core.environment_manager import EnvironmentManager
            return EnvironmentManager.get_adb_path()
        except (ImportError, RuntimeError) as exc:
            self._logger.debug(
                "EnvironmentManager adb resolution failed: %s — falling back to PATH",
                exc,
            )

        # Final fallback — hope it is on PATH
        return "adb"

    # ------------------------------------------------------------------
    # Low-Level Command Execution
    # ------------------------------------------------------------------

    def _run_cmd(
        self,
        args: List[str],
        timeout: int = 30,
        device_udid: Optional[str] = None,
    ) -> Tuple[int, str, str]:
        """Execute an ADB command.

        Args:
            args: ADB subcommand arguments (without ``adb`` prefix).
            timeout: Timeout in seconds.
            device_udid: If set, prepends ``-s <udid>``.

        Returns:
            Tuple of ``(return_code, stdout, stderr)``.

        Raises:
            ADBError: On non-zero return code or execution failure.
            ADBTimeoutError: On timeout.
        """
        cmd = [self._adb_path]
        if device_udid:
            cmd.extend(["-s", device_udid])
        cmd.extend(args)

        self._logger.debug(f"ADB: {' '.join(cmd)}")

        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise ADBTimeoutError(
                f"ADB command timed out after {timeout}s: {' '.join(cmd)}"
            )
        except FileNotFoundError:
            raise ADBError(
                f"ADB executable not found at '{self._adb_path}'. "
                "Set ANDROID_HOME or configure device.adb_path."
            )
        except OSError as exc:
            raise ADBError(f"ADB execution error: {exc}")

        if proc.returncode != 0:
            raise ADBError(
                f"ADB command failed (rc={proc.returncode}): "
                f"{' '.join(cmd)}\n"
                f"stderr: {proc.stderr.strip()}"
            )

        return proc.returncode, proc.stdout.strip(), proc.stderr.strip()

    # ------------------------------------------------------------------
    # Shell commands
    # ------------------------------------------------------------------

    def shell(
        self,
        device_udid: Optional[str],
        args: List[str],
        timeout: int = 20,
    ) -> Tuple[int, str, str]:
        """Run a shell command on a device (public wrapper around ``_run_cmd``).

        Args:
            device_udid: Target device UDID (None → default device).
            args: Shell command arguments (e.g. ``["am", "force-stop", pkg]``).
            timeout: Timeout in seconds.

        Returns:
            Tuple of ``(return_code, stdout, stderr)``.

        Raises:
            ADBError: On failure.
            ADBTimeoutError: On timeout.
        """
        return self._run_cmd(
            ["shell"] + list(args),
            timeout=timeout,
            device_udid=device_udid,
        )

    # ------------------------------------------------------------------
    # Device Discovery
    # ------------------------------------------------------------------

    def get_connected_devices(self) -> List[Dict[str, str]]:
        """List all connected Android devices.

        Returns:
            List of dicts with keys ``udid``, ``status``, ``model``, ``product``.
        """
        devices: List[Dict[str, str]] = []
        try:
            _rc, stdout, _stderr = self._run_cmd(["devices", "-l"], timeout=10)
        except ADBError:
            return devices

        lines = stdout.splitlines()
        # Skip header line ("List of devices attached")
        for line in lines:
            if not line.strip() or line.startswith("List of"):
                continue
            parts = line.split()
            if len(parts) < 2:
                continue

            device: Dict[str, str] = {
                "udid": parts[0],
                "status": parts[1],
            }

            # Parse key:value pairs after the status
            for part in parts[2:]:
                if ":" in part:
                    key, _, value = part.partition(":")
                    device[key.lower()] = value

            devices.append(device)

        return devices

    def is_device_online(self, device_udid: str) -> bool:
        """Check if a specific device is online and authorised.

        Returns:
            True if the device appears with status ``device``.
        """
        devices = self.get_connected_devices()
        return any(
            d["udid"] == device_udid and d.get("status") == "device"
            for d in devices
        )

    def wait_for_device(self, device_udid: str, timeout: int = 30) -> bool:
        """Wait until a device is online.

        Polls ``adb devices`` until the device appears with status ``device``.

        Returns:
            True if the device became available within *timeout* seconds.
        """
        import time

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self.is_device_online(device_udid):
                return True
            time.sleep(2)
        return False

    # ------------------------------------------------------------------
    # Shell Property Queries
    # ------------------------------------------------------------------

    def get_device_property(self, device_udid: str, prop: str) -> str:
        """Read an Android system property via ``getprop``.

        Returns:
            The property value, or an empty string on failure.
        """
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "getprop", prop],
                timeout=10,
                device_udid=device_udid,
            )
            return stdout.strip()
        except ADBError:
            return ""

    def get_device_model(self, device_udid: str) -> str:
        """Get the human-readable device model."""
        return self.get_device_property(device_udid, "ro.product.model")

    def get_device_manufacturer(self, device_udid: str) -> str:
        """Get the device manufacturer."""
        return self.get_device_property(device_udid, "ro.product.manufacturer")

    def get_android_version(self, device_udid: str) -> str:
        """Get the Android version (e.g. ``14``)."""
        return self.get_device_property(device_udid, "ro.build.version.release")

    def get_api_level(self, device_udid: str) -> str:
        """Get the SDK API level (e.g. ``34``)."""
        return self.get_device_property(device_udid, "ro.build.version.sdk")

    def get_screen_resolution(self, device_udid: str) -> str:
        """Get the screen resolution via ``wm size``.

        Returns:
            e.g. ``1080x2400``, or empty string on failure.
        """
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "wm", "size"],
                timeout=10,
                device_udid=device_udid,
            )
            # Output: "Physical size: 1080x2400"
            if ":" in stdout:
                return stdout.split(":")[-1].strip()
            return stdout.strip()
        except ADBError:
            return ""

    def get_screen_density(self, device_udid: str) -> str:
        """Get the screen density DPI via ``wm density``.

        Returns:
            e.g. ``440``, or empty string on failure.
        """
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "wm", "density"],
                timeout=10,
                device_udid=device_udid,
            )
            if ":" in stdout:
                return stdout.split(":")[-1].strip()
            return stdout.strip()
        except ADBError:
            return ""

    def get_device_locale(self, device_udid: str) -> str:
        """Get the device locale."""
        lang = self.get_device_property(device_udid, "persist.sys.locale")
        if not lang:
            lang = self.get_device_property(device_udid, "ro.product.locale")
        if not lang:
            lang = self.get_device_property(device_udid, "persist.sys.language")
        return lang or "en-US"

    def get_device_name(self, device_udid: str) -> str:
        """Get a human-readable device name.

        Falls back: ``ro.product.name`` → ``ro.product.device`` → ``ro.product.model``.
        """
        name = self.get_device_property(device_udid, "ro.product.name")
        if not name:
            name = self.get_device_property(device_udid, "ro.product.device")
        if not name:
            name = self.get_device_model(device_udid)
        return name

    # ------------------------------------------------------------------
    # Package Management
    # ------------------------------------------------------------------

    def is_package_installed(self, device_udid: str, package_name: str) -> bool:
        """Check if a package is installed on the device.

        Returns:
            True if the package appears in ``pm list packages``.
        """
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "pm", "list", "packages", package_name],
                timeout=10,
                device_udid=device_udid,
            )
            return package_name in stdout
        except ADBError:
            return False

    def get_package_version_info(
        self, device_udid: str, package_name: str
    ) -> Dict[str, str]:
        """Get installed package version info via ``dumpsys package``.

        ``dumpsys`` may output version fields in two formats:
          - ``versionCode=12``
          - ``versionCode=12 minSdk=16 targetSdk=28``  (single line, multi-key)

        Only the first integer is extracted for ``versionCode`` so the
        APK version comparator always receives a parseable int.

        Returns:
            Dict with keys ``versionName`` and ``versionCode`` (both strings),
            or an empty dict if the package is not installed.
        """
        import re

        result: Dict[str, str] = {}
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "dumpsys", "package", package_name],
                timeout=10,
                device_udid=device_udid,
            )
            for line in stdout.splitlines():
                line = line.strip()
                if line.startswith("versionName="):
                    result["versionName"] = line.split("=", 1)[1].strip()
                elif line.startswith("versionCode="):
                    # Extract the leading integer only ("12 minSdk=16 ..." → "12")
                    code_match = re.match(r"versionCode=(\d+)", line)
                    if code_match:
                        result["versionCode"] = code_match.group(1)
        except ADBError:
            pass
        return result

    def install_apk(
        self,
        device_udid: str,
        apk_path: str,
        reinstall: bool = True,
        allow_downgrade: bool = False,
        timeout: int = 120,
    ) -> bool:
        """Install an APK on the device via ``adb install``.

        Args:
            device_udid: Target device.
            apk_path: Absolute path to the APK file.
            reinstall: Use ``-r`` (replace existing app).
            allow_downgrade: Use ``-d`` (allow version code downgrade).
            timeout: ADB command timeout.

        Returns:
            True if installation succeeded.
        """
        args = ["install"]
        if reinstall:
            args.append("-r")
        if allow_downgrade:
            args.append("-d")
        # Grant all runtime permissions automatically
        args.extend(["-g", apk_path])

        try:
            self._run_cmd(args, timeout=timeout, device_udid=device_udid)
            self._logger.info(f"APK installed successfully on {device_udid}: {apk_path}")
            return True
        except ADBError as exc:
            self._logger.error(f"APK installation failed on {device_udid}: {exc}")
            return False

    def uninstall_package(
        self, device_udid: str, package_name: str, timeout: int = 30
    ) -> bool:
        """Uninstall a package from the device."""
        try:
            self._run_cmd(
                ["uninstall", package_name],
                timeout=timeout,
                device_udid=device_udid,
            )
            self._logger.info(f"Package uninstalled from {device_udid}: {package_name}")
            return True
        except ADBError:
            self._logger.warning(
                f"Failed to uninstall {package_name} from {device_udid} "
                "(may not be installed)"
            )
            return False

    def clear_package_data(
        self, device_udid: str, package_name: str, timeout: int = 15
    ) -> bool:
        """Clear app data for a package via ``pm clear``."""
        try:
            self._run_cmd(
                ["shell", "pm", "clear", package_name],
                timeout=timeout,
                device_udid=device_udid,
            )
            self._logger.info(f"Data cleared for {package_name} on {device_udid}")
            return True
        except ADBError:
            return False

    def grant_permission(
        self,
        device_udid: str,
        package_name: str,
        permission: str,
    ) -> bool:
        """Grant a specific Android permission to the package."""
        try:
            self._run_cmd(
                ["shell", "pm", "grant", package_name, permission],
                timeout=10,
                device_udid=device_udid,
            )
            return True
        except ADBError:
            return False

    def grant_all_common_permissions(
        self,
        device_udid: str,
        package_name: str,
    ) -> Dict[str, bool]:
        """Grant all common runtime permissions to the package.

        Returns:
            Dict mapping permission → success status.
        """
        common_permissions = [
            "android.permission.ACCESS_FINE_LOCATION",
            "android.permission.ACCESS_COARSE_LOCATION",
            "android.permission.CAMERA",
            "android.permission.READ_EXTERNAL_STORAGE",
            "android.permission.WRITE_EXTERNAL_STORAGE",
            "android.permission.READ_CONTACTS",
            "android.permission.READ_PHONE_STATE",
            "android.permission.POST_NOTIFICATIONS",
        ]
        results: Dict[str, bool] = {}
        for perm in common_permissions:
            results[perm] = self.grant_permission(device_udid, package_name, perm)
        return results

    # ------------------------------------------------------------------
    # AAPT (APK Metadata)
    # ------------------------------------------------------------------

    def get_apk_version_info(self, apk_path: str) -> Dict[str, str]:
        """Extract version information from an APK file using ``aapt dump badging``.

        Falls back to ``apkanalyzer`` if ``aapt`` is not available.

        Returns:
            Dict with keys ``packageName``, ``versionName``, ``versionCode``,
            or an empty dict on failure.
        """
        result: Dict[str, str] = {}

        # Try aapt first
        aapt = self._resolve_aapt_path()
        if aapt:
            try:
                cmd = [aapt, "dump", "badging", apk_path]
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                if proc.returncode == 0:
                    return self._parse_aapt_output(proc.stdout)
            except (subprocess.TimeoutExpired, OSError):
                pass

        # Fallback: try apkanalyzer
        result = self._try_apkanalyzer(apk_path)
        if result:
            return result

        self._logger.error(
            f"Could not extract version info from APK: {apk_path}. "
            "Ensure aapt or apkanalyzer is available."
        )
        return result

    def _resolve_aapt_path(self) -> Optional[str]:
        """Resolve the ``aapt`` executable path.

        Uses ``EnvironmentManager.get_aapt_path()`` which reads
        ``ANDROID_SDK_ROOT`` / ``ANDROID_HOME`` from the system and
        selects the latest build-tools version automatically.
        """
        try:
            from core.environment_manager import EnvironmentManager
            return EnvironmentManager.get_aapt_path()
        except (ImportError, RuntimeError):
            pass
        return None

    def _parse_aapt_output(self, output: str) -> Dict[str, str]:
        """Parse ``aapt dump badging`` output for version info."""
        result: Dict[str, str] = {}
        for line in output.splitlines():
            line = line.strip()
            if line.startswith("package:"):
                # package: name='com.swag...' versionCode='3' versionName='3.2.1'
                for part in line.split():
                    if part.startswith("name="):
                        result["packageName"] = part.split("=", 1)[1].strip("'\"")
                    elif part.startswith("versionCode="):
                        result["versionCode"] = part.split("=", 1)[1].strip("'\"")
                    elif part.startswith("versionName="):
                        result["versionName"] = part.split("=", 1)[1].strip("'\"")
        return result

    def _try_apkanalyzer(self, apk_path: str) -> Dict[str, str]:
        """Fallback: use ``apkanalyzer`` (part of Android cmdline-tools)."""
        result: Dict[str, str] = {}
        try:
            cmd = [
                "apkanalyzer", "manifest", "print", apk_path,
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            if proc.returncode == 0:
                # Parse the manifest XML output for version info
                import re
                pkg_match = re.search(r'package="([^"]+)"', proc.stdout)
                ver_match = re.search(r'android:versionName="([^"]+)"', proc.stdout)
                code_match = re.search(r'android:versionCode="([^"]+)"', proc.stdout)
                if pkg_match:
                    result["packageName"] = pkg_match.group(1)
                if ver_match:
                    result["versionName"] = ver_match.group(1)
                if code_match:
                    result["versionCode"] = code_match.group(1)
        except Exception:
            pass
        return result

    # ------------------------------------------------------------------
    # Screen & Wake Management
    # ------------------------------------------------------------------

    def wake_screen(self, device_udid: str) -> bool:
        """Wake up the device screen if it is off.

        Sends POWER (KEYCODE_WAKEUP) and attempts to dismiss the keyguard.

        Returns:
            True if the screen was woken (or was already awake).
        """
        try:
            # Wake up the screen
            self._run_cmd(
                ["shell", "input", "keyevent", "KEYCODE_WAKEUP"],
                timeout=5,
                device_udid=device_udid,
            )
            return True
        except ADBError:
            self._logger.warning(f"Failed to wake screen for {device_udid}")
            return False

    def is_screen_locked(self, device_udid: str) -> Optional[bool]:
        """Check if the device screen is locked.

        Returns:
            True if locked, False if unlocked, None if unknown.
        """
        try:
            _rc, stdout, _stderr = self._run_cmd(
                ["shell", "dumpsys", "window"],
                timeout=5,
                device_udid=device_udid,
            )
            # Check various lock screen indicators
            keyguard_indicators = [
                "mShowingDream=true",
                "mDreamingLockscreen=true",
                "isStatusBarKeyguard=true",
                "mKeyguardGoingAway=false",
            ]
            for line in stdout.splitlines():
                line = line.strip()
                if any(indicator in line for indicator in keyguard_indicators):
                    return True
                if "mKeyguardOccluded=true" in line:
                    return False
            return False
        except ADBError:
            return None

    def try_unlock_screen(self, device_udid: str) -> bool:
        """Attempt to unlock the device screen.

        Tries:
          1. Wake up the screen (KEYCODE_WAKEUP).
          2. Swipe up to dismiss the lock screen (for swipe-to-unlock devices).
          3. Send MENU key (alternative unlock trigger on some devices).

        Note: This **cannot** unlock a PIN/pattern/password lock.
              For secure locks, the user must disable the lock screen.

        Returns:
            True if the screen appears to be unlocked.
        """
        self.wake_screen(device_udid)

        # Try swipe up to unlock ("Swipe up to unlock" screens)
        try:
            # Swipe from bottom to middle (simulates swipe-to-unlock)
            self._run_cmd(
                ["shell", "input", "swipe", "540", "1500", "540", "500", "300"],
                timeout=5,
                device_udid=device_udid,
            )
        except ADBError:
            pass

        # Also try MENU key (works on some devices)
        try:
            self._run_cmd(
                ["shell", "input", "keyevent", "KEYCODE_MENU"],
                timeout=5,
                device_udid=device_udid,
            )
        except ADBError:
            pass

        # Small wait for transitions
        import time
        time.sleep(1)

        is_locked = self.is_screen_locked(device_udid)
        if is_locked is False:
            self._logger.info(f"Screen unlocked successfully for {device_udid}")
            return True
        elif is_locked is None:
            self._logger.warning(f"Could not determine lock state for {device_udid} — assuming unlocked")
            return True
        else:
            self._logger.warning(
                f"Screen is locked for {device_udid}. "
                "If the device has a PIN/pattern/password lock, disable it in "
                "Settings → Security → Screen Lock → None/Swipe, "
                "or enable Developer Options → Stay Awake."
            )
            return False

    def capture_screen(
        self,
        device_udid: str,
        output_dir: str,
        prefix: str = "screenshot",
    ) -> Optional[str]:
        """Capture the device screen via ``adb exec-out screencap -p``.

        Used as a fallback when no Appium driver exists (e.g. driver-init
        failures) so a failure screenshot is always produced.

        Args:
            device_udid: Target device UDID.
            output_dir: Directory to save the PNG into (created if missing).
            prefix: Filename prefix (test name).

        Returns:
            Absolute path to the saved PNG, or None on failure.
        """
        from datetime import datetime as _dt

        try:
            os.makedirs(output_dir, exist_ok=True)
            # Reuse ScreenshotManager's canonical sanitizer to avoid a second
            # implementation of the same filename-cleanup logic.
            from core.screenshot_manager import ScreenshotManager

            safe_prefix = ScreenshotManager._sanitize_filename(prefix)[:80]
            # Millisecond precision + thread id to avoid collisions between
            # parallel xdist workers capturing in the same second.
            timestamp = _dt.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
            timestamp += f"_t{threading.get_ident()}"
            filename = f"{safe_prefix}_{timestamp}_adb.png"
            filepath = os.path.join(output_dir, filename)

            cmd = [self._adb_path]
            if device_udid:
                cmd.extend(["-s", device_udid])
            cmd.extend(["exec-out", "screencap", "-p"])

            self._logger.debug(f"ADB screencap: {' '.join(cmd)}")
            proc = subprocess.run(
                cmd, capture_output=True, timeout=30,
            )
            if proc.returncode != 0:
                self._logger.error(
                    f"ADB screencap failed (rc={proc.returncode}): "
                    f"{proc.stderr.decode(errors='replace')[:200]}"
                )
                return None
            if not proc.stdout:
                self._logger.error("ADB screencap returned empty output")
                return None

            with open(filepath, "wb") as fh:
                fh.write(proc.stdout)
            self._logger.info(f"ADB screenshot saved: {filepath}")
            return filepath
        except Exception as exc:
            self._logger.error(f"ADB screencap failed: {exc}")
            return None

    # ------------------------------------------------------------------
    # ADB Server Management
    # ------------------------------------------------------------------

    def restart_adb_server(self) -> bool:
        """Kill and restart the ADB server.

        Returns:
            True if both commands succeeded.
        """
        try:
            self._run_cmd(["kill-server"], timeout=10)
        except ADBError:
            pass

        try:
            self._run_cmd(["start-server"], timeout=10)
            self._logger.info("ADB server restarted")
            return True
        except ADBError as exc:
            self._logger.error(f"Failed to start ADB server: {exc}")
            return False
