"""
Driver Factory for creating Appium WebDriver instances.

Implements the Factory pattern to create platform-specific
Appium drivers (Android/iOS) based on configuration.

Enhanced with:
  - **Intelligent APK Installation** — ensures the correct APK version
    is installed on each device, once per session, before creating the session.
  - **Automatic Device Capability Discovery** — auto-detects connected devices
    and generates/loads capability profiles without manual editing.
"""

from pathlib import Path
from typing import Any, Dict, Optional

import os

from appium import webdriver
from appium.options.android import UiAutomator2Options
from appium.webdriver import Remote

from config.capabilities import AndroidCapabilities
from config.config_reader import ConfigReader
from core.adb_utility import ADBDeviceOfflineError, ADBUtility
from core.apk_installer import APKInstallationManager, DeviceNotConnectedError
from core.device_discovery_service import DeviceCapabilityManager, DeviceDiscoveryService
from core.session_recovery import SessionRecoveryManager
from utils.logger import get_logger


class DriverFactory:
    """Factory class for creating Appium WebDriver instances.

    Creates appropriate driver instances based on the configured
    platform (Android/iOS) and device settings.
    Uses Appium 4.x options API (W3C-compliant).

    The factory now:
      1. Auto-discovers device capabilities (no manual editing needed).
      2. Pre-installs the APK with version checking (once per device per session).
      3. Falls back to the traditional capability path if auto-discovery is disabled.
    """

    def __init__(self, config: Optional[ConfigReader] = None):
        self._config = config or ConfigReader()
        self._logger = get_logger(__name__)

        # New: Integrated services
        self._adb = ADBUtility(self._config)
        self._apk_installer = APKInstallationManager(self._config, self._adb)
        self._discovery = DeviceDiscoveryService(self._config, self._adb)
        self._device_capability_mgr = DeviceCapabilityManager(
            self._config, self._adb
        )
        # Automatic session recovery: detects a dead/lost Appium session
        # (socket hang up, dead uiautomator2 instrumentation) and reconnects
        # a fresh driver instead of cascading failures through the run.
        self._session_recovery = SessionRecoveryManager(self._adb)

        # Legacy capability builder (fallback path)
        self._legacy_capability_builder = AndroidCapabilities(self._config)

    @staticmethod
    def _caps_to_options(capabilities: Dict[str, Any]) -> UiAutomator2Options:
        """Convert a capabilities dict to UiAutomator2Options."""
        options = UiAutomator2Options()
        options.load_capabilities(capabilities)
        return options

    def create_driver(
        self,
        appium_url: Optional[str] = None,
        capabilities: Optional[Dict[str, Any]] = None,
        device_udid: Optional[str] = None,
    ) -> Remote:
        """Create an Appium WebDriver instance.

        The workflow is:
          1. Resolve device UDID (from explicit value, config, or auto-detect).
          2. Build capabilities (auto-discovered or from config).
          3. Ensure the correct APK version is installed on the device.
          4. Create the Appium session.

        Args:
            appium_url: Appium server URL (defaults to config value).
            capabilities: Explicit capabilities dict (overrides auto-discovery).
            device_udid: Specific device UDID for this session.

        Returns:
            A configured Appium WebDriver instance.

        Raises:
            RuntimeError: If driver creation fails.
            DeviceNotConnectedError: If the target device is not available.
        """
        url = appium_url or self._config.get("appium.url", "http://localhost:4723")

        # ------------------------------------------------------------------
        # Step 0: Verify preconditions (Appium server, SDK, adb, APK, device)
        # ------------------------------------------------------------------
        self._ensure_session_preconditions()

        # ------------------------------------------------------------------
        # Step 1: Resolve device UDID (explicit > config > auto-detect+retry)
        # ------------------------------------------------------------------
        udid = device_udid or self._config.get("device.udid", "") or ""
        if not udid:
            # Auto-detect with retry — NEVER swallow the error silently.
            # A meaningful DeviceNotConnectedError (with adb output, env
            # snapshot and troubleshooting steps) propagates to the caller.
            retries = int(self._config.get("device.discovery_retries", 5))
            devices = self._discovery.discover_with_retry(retries=retries)
            selected = self._discovery.select_device(None)
            udid = selected.get("udid", "")
            if not udid and devices:
                udid = devices[0].get("udid", "")
            self._logger.info(f"Auto-selected device: {udid}")
        else:
            # A UDID was explicitly requested — verify it is actually online.
            try:
                self._discovery.select_device(udid)
            except DeviceNotConnectedError:
                raise

        # ------------------------------------------------------------------
        # Step 2: Build capabilities
        # ------------------------------------------------------------------
        if capabilities:
            # Explicit capabilities provided — use as-is
            caps = capabilities
            self._logger.info("Using explicitly provided capabilities")
        else:
            # Auto-discover or use legacy capability builder
            caps = self._build_capabilities(udid)

        self._logger.info(
            f"Creating driver session - URL: {url}, "
            f"Platform: {caps.get('platformName', 'Android')}, "
            f"Device: {caps.get('appium:deviceName', 'unknown')}"
        )

        # ------------------------------------------------------------------
        # Step 3: Ensure screen is awake and unlocked
        # ------------------------------------------------------------------
        if udid:
            try:
                unlocked = self._adb.try_unlock_screen(udid)
                if not unlocked:
                    self._logger.warning(
                        "=" * 70
                    )
                    self._logger.warning(
                        "SCREEN LOCK DETECTED! The device %s appears to be locked.\n"
                        "Tests WILL FAIL if they need to interact with the app.\n"
                        "Please UNLOCK the device and disable the lock screen:\n"
                        "  Settings → Security → Screen Lock → None/Swipe\n"
                        "Or enable: Developer Options → Stay Awake",
                        udid,
                    )
                    self._logger.warning(
                        "=" * 70
                    )
            except Exception as exc:
                self._logger.debug(f"Screen unlock attempt (non-fatal): {exc}")

        # ------------------------------------------------------------------
        # Step 4: Ensure APK is installed (once per device)
        # ------------------------------------------------------------------
        if udid and not self._config.get("app.skip_installation_check", False):
            apk_path = caps.get("appium:app", "")
            app_package = caps.get("appium:appPackage", "com.swaglabsmobileapp")
            if apk_path:
                try:
                    self._apk_installer.ensure_app_installed(
                        device_udid=udid,
                        apk_path=apk_path,
                        package_name=app_package,
                    )
                except DeviceNotConnectedError:
                    raise
                except Exception as exc:
                    self._logger.warning(
                        f"APK installation pre-check failed (non-fatal): {exc}"
                    )
            else:
                self._logger.debug("No APK path in capabilities — skipping installation check")

        # ------------------------------------------------------------------
        # Step 4: Create the Appium session (self-healing on session loss)
        # ------------------------------------------------------------------
        # A session-creation failure such as "The instrumentation process
        # cannot be initialized" or "socket hang up" usually means a
        # PREVIOUS session died abruptly and left stale uiautomator2 server
        # processes on the device.  Instead of failing the whole run, clean
        # up the stale processes and retry the session creation once.
        try:
            options = self._caps_to_options(caps)
            driver = webdriver.Remote(
                command_executor=url,
                options=options,
            )
            self._logger.info(
                f"Driver session created successfully. "
                f"Session ID: {driver.session_id}"
            )
            return driver
        except Exception as e:
            if self._session_recovery.is_session_loss_error(e):
                self._logger.warning(
                    f"Session creation failed (session-loss: {e}) — "
                    "cleaning up stale uiautomator2 processes and retrying once"
                )
                try:
                    self._session_recovery.cleanup_stale_sessions(udid)
                    options = self._caps_to_options(caps)
                    driver = webdriver.Remote(
                        command_executor=url,
                        options=options,
                    )
                    self._logger.info(
                        f"Driver session created successfully after recovery. "
                        f"Session ID: {driver.session_id}"
                    )
                    return driver
                except Exception as e2:
                    self._logger.error(
                        f"Failed to create driver session after recovery: {e2}"
                    )
                    raise RuntimeError(
                        f"Driver creation failed after session recovery: {e2}"
                    ) from e2
            self._logger.error(f"Failed to create driver session: {e}")
            raise RuntimeError(f"Driver creation failed: {e}") from e

    def create_android_driver(
        self, device_udid: Optional[str] = None
    ) -> Remote:
        """Create an Android-specific driver instance.

        Args:
            device_udid: Optional specific device UDID.

        Returns:
            Android Appium WebDriver instance.
        """
        return self.create_driver(device_udid=device_udid)

    def is_session_alive(self, driver: Optional[Remote] = None) -> bool:
        """Check whether an Appium driver session is still responsive.

        Performs a cheap liveness probe (``current_package`` round-trip).
        A dead session (socket hang up / invalid session id) returns False.

        Args:
            driver: The driver to probe (None → returns False).

        Returns:
            True if the session is alive, False otherwise.
        """
        return self._session_recovery.is_session_alive(driver)

    def recover_session(
        self, device_udid: Optional[str], old_driver: Optional[Remote] = None
    ) -> Remote:
        """Recover from a dead session: cleanup stale processes + reconnect.

        Quits the dead driver (best-effort), force-stops stale uiautomator2
        processes on the device, and creates a brand-new driver session.

        Args:
            device_udid: Device to reconnect on.
            old_driver: The dead driver to quit (best-effort).

        Returns:
            A fresh, healthy Appium driver.
        """
        return self._session_recovery.recover_session(
            device_udid=device_udid,
            create_driver=self.create_driver,
            old_driver=old_driver,
        )

    # ------------------------------------------------------------------
    # Pre-session verification (Task 4 — automatic configuration)
    # ------------------------------------------------------------------

    def _ensure_session_preconditions(self) -> None:
        """Verify everything required to create a driver before doing so.

        Idempotent and non-fatal on warnings. Performs:

          1. Environment validation (SDK, platform-tools, adb, JAVA_HOME,
             Node.js, npm, Appium, UiAutomator2 driver). Malformed/quoted
             environment variables are reported. Never overwrites Windows
             environment variables.
          2. Ensure an Appium server is running (start if necessary, wait
             until ready). Delegates to the singleton ``AppiumServerManager``
             which is also started by ``conftest`` — calling it again is a
             cheap no-op when the server is already up.
          3. Verify the configured APK file exists on disk.

        Raises:
            RuntimeError: If the Appium server cannot be started.
        """
        # 1. Environment validation (warnings only — do not abort the run;
        #    the real errors will surface at session creation with context).
        try:
            from core.environment_manager import EnvironmentManager

            checks = EnvironmentManager.validate_all(raise_on_error=False)
            failed = [name for name, ok in checks.items() if not ok]
            for name, ok in checks.items():
                mark = "OK" if ok else "FAIL"
                self._logger.info(f"Environment check | {name}: {mark}")
            if failed:
                self._logger.warning(
                    "Environment validation reported failures for: "
                    + ", ".join(failed)
                )
                # Surface malformed env-var values explicitly
                malformed = EnvironmentManager.detect_malformed_env_vars()
                for m in malformed:
                    self._logger.warning(m)
        except Exception as exc:
            self._logger.debug(f"Environment validation skipped: {exc}")

        # 2. Ensure Appium server is running (start if necessary)
        try:
            from core.appium_server_manager import AppiumServerManager

            mgr = AppiumServerManager(self._config)
            if mgr.start():
                self._logger.info(
                    f"Appium server is running on {mgr.host}:{mgr.get_port()}"
                )
        except Exception as exc:
            self._logger.error(f"Could not ensure Appium server is running: {exc}")
            raise RuntimeError(f"Appium server not available: {exc}") from exc

        # 3. Verify the APK file exists
        apk_path = self._config.get("app.path", "apps/sauce-labs-demo.apk")
        resolved = apk_path
        if not os.path.isabs(resolved):
            framework_root = Path(__file__).resolve().parent.parent
            resolved = str(framework_root / apk_path)
        if not os.path.isfile(resolved):
            self._logger.error(f"APK file not found: {resolved}")
            raise RuntimeError(f"APK file not found: {resolved}")
        self._logger.info(f"APK verified: {resolved}")

    def _build_capabilities(
        self, device_udid: Optional[str] = None
    ) -> Dict[str, Any]:
        """Build desired capabilities with auto-discovery as the primary path.

        Priority:
          1. Auto-discovery via ``DeviceCapabilityManager`` (if device is online).
          2. Legacy ``AndroidCapabilities`` (from config YAML, fallback).

        This method tries auto-discovery first and falls back gracefully.
        """
        # Try auto-discovery first
        udid = device_udid or ""
        auto_discovery_enabled = self._config.get(
            "device.auto_discovery", True
        )

        if auto_discovery_enabled and udid:
            try:
                caps = self._device_capability_mgr.get_capabilities(
                    device_udid=udid
                )
                self._logger.info(
                    f"Capabilities auto-discovered for {udid}"
                )
                return caps
            except (ADBDeviceOfflineError, Exception) as exc:
                self._logger.warning(
                    f"Auto-discovery failed for {udid}: {exc}. "
                    "Falling back to configured capabilities."
                )

        # Fallback: use the legacy capability builder
        capability_manager = self._legacy_capability_builder
        caps = capability_manager.get_capabilities(device_udid or "")
        self._logger.info(
            f"Capabilities loaded from configuration (fallback path)"
        )
        return caps

    def create_driver_for_device(
        self, device_config: Dict[str, Any]
    ) -> Remote:
        """Create a driver for a specific device configuration.

        Args:
            device_config: Dictionary with device configuration keys.

        Returns:
            Appium WebDriver for the specified device.
        """
        udid = device_config.get("udid", "")
        return self.create_android_driver(device_udid=udid)
