"""
APK Installation Manager — intelligent, once-per-session APK installation.

This module is the single source of truth for APK lifecycle management.
It replaces the naive "every test reinstalls" pattern with a smart
version-aware installation strategy.

Key features:
  - Reads versionName and versionCode from the local APK file.
  - Checks installed version on the device via ``adb shell dumpsys package``.
  - Installs **only** when:
      * The package is not installed at all.
      * The installed version code is older than the APK version code.
      * (Optionally) The installed version is newer but ``force_downgrade`` is True.
  - Caches the installation decision per device so subsequent tests in the
    same session skip the check entirely (sub-second overhead).

Flow::

    manager = APKInstallationManager()
    manager.ensure_app_installed(
        device_udid="R58N51XXXXX",
        apk_path="/path/to/app.apk",
        package_name="com.example.app",
    )
    # Returns True → APK is ready; no need to install again for this device.

Integration:
  - Called from ``DriverFactory`` / ``CapabilityManager`` **before** creating
    the Appium session.
  - Requires zero changes to existing test cases.
"""

import os
import threading
from typing import Any, Dict, Optional

from config.config_reader import ConfigReader
from core.adb_utility import ADBUtility
from core.installation_cache import AppInstallationCache, InstallState
from utils.logger import get_logger

# ---- Configuration keys (can be overridden in YAML) -------------------------

CONFIG_FORCE_DOWNGRADE = "app.force_downgrade"
CONFIG_SKIP_INSTALLATION = "app.skip_installation_check"


class APKVersionError(Exception):
    """Raised when APK version information cannot be determined."""


class APKInstallationError(Exception):
    """Raised when APK installation fails after all retries."""


class DeviceNotConnectedError(Exception):
    """Raised when the target device is not connected or offline."""


class APKVersionComparator:
    """Compares APK versions to decide whether (re)installation is needed.

    Follows semantic versioning conventions for human-readable comparison
    and uses ``versionCode`` (integer) as the authoritative comparison key.
    """

    @staticmethod
    def needs_installation(
        apk_version_info: Dict[str, str],
        installed_version_info: Dict[str, str],
        force_downgrade: bool = False,
    ) -> str:
        """Determine whether the APK should be installed on the device.

        Args:
            apk_version_info: From the local APK (keys: ``versionName``, ``versionCode``).
            installed_version_info: From the device (keys: ``versionName``, ``versionCode``).
            force_downgrade: If True, allow downgrading when installed version is newer.

        Returns:
            One of ``"skip"``, ``"install"``, ``"reinstall"``, ``"downgrade"``.
        """
        apk_code = APKVersionComparator._parse_version_code(
            apk_version_info.get("versionCode", "0")
        )
        installed_code = APKVersionComparator._parse_version_code(
            installed_version_info.get("versionCode", "0")
        )
        apk_name = apk_version_info.get("versionName", "unknown")
        installed_name = installed_version_info.get("versionName", "unknown")

        if apk_code is None or apk_code == 0:
            # Cannot determine APK version — install to be safe
            return "install"

        # Compare version codes
        if apk_code > installed_code:
            # APK is newer → upgrade
            return "install"
        elif apk_code < installed_code:
            # Device has a newer version than our APK
            if force_downgrade:
                return "downgrade"
            return "skip"
        else:
            # Same version code → no action needed
            return "skip"

    @staticmethod
    def _parse_version_code(version_code_str: str) -> Optional[int]:
        """Parse a version code string to an integer.

        Handles both ``versionCode=3`` and ``versionCode=300000001`` formats.
        Returns ``None`` if parsing fails.
        """
        try:
            return int(version_code_str.strip())
        except (ValueError, AttributeError):
            return None


class APKInstallationManager:
    """Intelligent APK installation manager.

    Ensures the correct APK version is installed on each connected device,
    running the full version check **at most once per device per session**.

    Usage (called by DriverFactory before session creation)::

        mgr = APKInstallationManager()
        installed = mgr.ensure_app_installed(
            device_udid="9TUK5TYL7HDI8DRG",
            apk_path="/path/to/app.apk",
            package_name="com.swaglabsmobileapp",
        )
        # installed == True → driver session can proceed
    """

    def __init__(
        self,
        config: Optional[ConfigReader] = None,
        adb: Optional[ADBUtility] = None,
    ) -> None:
        self._config = config or ConfigReader()
        self._adb = adb or ADBUtility(self._config)
        self._cache = AppInstallationCache.get_instance()
        self._logger = get_logger(__name__)
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def ensure_app_installed(
        self,
        device_udid: str,
        apk_path: str,
        package_name: str,
    ) -> bool:
        """Ensure the correct APK version is installed on *device_udid*.

        This is the main entry point. It:

          1. Checks the per-device cache (fast, sub-millisecond).
          2. If not cached, verifies device connectivity.
          3. Reads version info from the local APK file.
          4. Checks the installed version on the device.
          5. Compares versions and installs / skips / upgrades / downgrades.
          6. Caches the decision for the remainder of the session.

        Args:
            device_udid: Target device UDID.
            apk_path: Absolute or project-relative path to the APK file.
            package_name: Android package name.

        Returns:
            True if the APK is correctly installed and ready; False otherwise.

        Raises:
            DeviceNotConnectedError: If the device is offline.
            APKInstallationError: If installation fails and retries are exhausted.
        """
        # ------------------------------------------------------------------
        # 1. Fast-path: already checked this device this session
        # ------------------------------------------------------------------
        if self._cache.is_installed(device_udid):
            self._logger.debug(
                f"Installation cache hit for {device_udid} — skipping check"
            )
            return True

        if self._cache.is_failed(device_udid):
            self._logger.warning(
                f"Installation previously failed for {device_udid} — will retry"
            )

        # Thread-safe: only one thread performs the version check per device
        with self._lock:
            # Double-check after acquiring lock
            if self._cache.is_installed(device_udid):
                return True

            # ------------------------------------------------------------------
            # 2. Resolve APK path
            # ------------------------------------------------------------------
            resolved_apk = self._resolve_apk_path(apk_path)
            if not resolved_apk:
                self._logger.error(f"APK file not found: {apk_path}")
                self._cache.mark_failed(device_udid)
                return False

            if not os.path.isfile(resolved_apk):
                self._logger.error(f"APK file does not exist: {resolved_apk}")
                self._cache.mark_failed(device_udid)
                return False

            # ------------------------------------------------------------------
            # 3. Verify device connectivity
            # ------------------------------------------------------------------
            if not self._adb.is_device_online(device_udid):
                self._logger.error(f"Device {device_udid} is not online")
                raise DeviceNotConnectedError(
                    f"Device {device_udid} is not connected or not authorised. "
                    "Check USB connection and USB debugging settings."
                )

            # ------------------------------------------------------------------
            # 4. Read APK version info from local file
            # ------------------------------------------------------------------
            self._logger.info(f"Reading version info from APK: {resolved_apk}")
            apk_info = self._adb.get_apk_version_info(resolved_apk)
            if not apk_info:
                self._logger.warning(
                    "Could not read version info from APK. "
                    "Will attempt installation anyway."
                )
                apk_info = {"versionName": "0", "versionCode": "0"}

            apk_package = apk_info.get("packageName", package_name)
            apk_version_name = apk_info.get("versionName", "unknown")
            apk_version_code = apk_info.get("versionCode", "0")
            self._logger.info(
                f"APK: package={apk_package}, "
                f"versionName={apk_version_name}, "
                f"versionCode={apk_version_code}"
            )

            # ------------------------------------------------------------------
            # 5. Check installed version on device
            # ------------------------------------------------------------------
            installed_info = self._adb.get_package_version_info(
                device_udid, apk_package
            )
            if installed_info:
                installed_name = installed_info.get("versionName", "unknown")
                installed_code = installed_info.get("versionCode", "0")
                self._logger.info(
                    f"Installed: package={apk_package}, "
                    f"versionName={installed_name}, "
                    f"versionCode={installed_code}"
                )
            else:
                self._logger.info(
                    f"Package '{apk_package}' is NOT installed on {device_udid}"
                )

            # ------------------------------------------------------------------
            # 6. Compare versions and decide action
            # ------------------------------------------------------------------
            force_downgrade = self._config.get(CONFIG_FORCE_DOWNGRADE, False)
            action = APKVersionComparator.needs_installation(
                apk_info, installed_info, force_downgrade
            )

            self._logger.info(
                f"Installation decision for {device_udid}: {action}"
            )

            # ------------------------------------------------------------------
            # 7. Execute the action
            # ------------------------------------------------------------------
            if action == "skip":
                self._cache.set_version_info(device_udid, installed_info)
                self._cache.mark_installed(device_udid)
                self._logger.info(
                    f"Installation skipped. "
                    f"Installed version {installed_info.get('versionName', '?')} "
                    f"(code {installed_info.get('versionCode', '?')}) matches APK."
                )
                return True

            elif action == "install":
                success = self._install_apk(device_udid, resolved_apk, reinstall=True)
            elif action == "reinstall":
                success = self._install_apk(device_udid, resolved_apk, reinstall=True)
            elif action == "downgrade":
                success = self._install_apk(
                    device_udid, resolved_apk, reinstall=True, allow_downgrade=True
                )
            else:
                self._logger.error(f"Unknown installation action: {action}")
                self._cache.mark_failed(device_udid)
                return False

            # ------------------------------------------------------------------
            # 8. Post-install: grant permissions and cache
            # ------------------------------------------------------------------
            if success:
                self._grant_permissions(device_udid, apk_package)
                new_installed_info = self._adb.get_package_version_info(
                    device_udid, apk_package
                )
                self._cache.set_version_info(device_udid, new_installed_info)
                self._cache.mark_installed(device_udid)
                self._logger.info(
                    f"Installation completed successfully for {device_udid}"
                )
                return True
            else:
                self._cache.mark_failed(device_udid)
                raise APKInstallationError(
                    f"APK installation failed for device {device_udid}. "
                    f"APK path: {resolved_apk}"
                )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _install_apk(
        self,
        device_udid: str,
        apk_path: str,
        reinstall: bool = True,
        allow_downgrade: bool = False,
        max_retries: int = 2,
    ) -> bool:
        """Install the APK with retry logic.

        Retries up to *max_retries* times on failure (e.g. timeout,
        device disconnected during install).
        """
        for attempt in range(1, max_retries + 1):
            self._logger.info(
                f"Installing APK on {device_udid} "
                f"(attempt {attempt}/{max_retries}): {apk_path}"
            )
            success = self._adb.install_apk(
                device_udid=device_udid,
                apk_path=apk_path,
                reinstall=reinstall,
                allow_downgrade=allow_downgrade,
            )
            if success:
                return True

            if attempt < max_retries:
                self._logger.warning(
                    f"Installation attempt {attempt} failed. Retrying..."
                )
                import time

                time.sleep(3)

        return False

    def _grant_permissions(self, device_udid: str, package_name: str) -> None:
        """Grant common runtime permissions after installation.

        This is a best-effort operation; failures are logged but not fatal.
        """
        try:
            self._adb.grant_all_common_permissions(device_udid, package_name)
        except Exception as exc:
            self._logger.warning(
                f"Failed to grant permissions for {package_name} "
                f"on {device_udid}: {exc}"
            )

    def _resolve_apk_path(self, apk_path: str) -> str:
        """Resolve the APK path to an absolute path.

        Handles relative paths (resolved from the framework root)
        and already-absolute paths.
        """
        if os.path.isabs(apk_path):
            return apk_path

        # Resolve relative to the framework root
        from pathlib import Path

        framework_root = Path(__file__).resolve().parent.parent
        resolved = framework_root / apk_path
        return str(resolved)

    # ------------------------------------------------------------------
    # Forced re-check
    # ------------------------------------------------------------------

    def force_recheck(self, device_udid: str) -> None:
        """Force the next ``ensure_app_installed`` call to re-evaluate.

        Useful after manual APK changes during a long test session.
        """
        self._cache.reset_device(device_udid)
        self._logger.info(f"Installation cache reset for {device_udid}")
