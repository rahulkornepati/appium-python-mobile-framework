"""
Device Discovery Service & Device Capability Manager.

Together these classes enable **zero-configuration** device capability management.
When a device is connected, the framework automatically:

  1. Detects the device via ADB.
  2. Reads hardware and software properties (model, API level, screen resolution, etc.).
  3. Generates a complete Appium capability profile.
  4. Caches the profile for reuse across sessions.

This eliminates the need to manually maintain desired capabilities in YAML/JSON files.

Design:
  - ``DeviceDiscoveryService``: focused on ADB-level device detection and property
    collection (single responsibility).
  - ``DeviceCapabilityManager``: orchestrates discovery, caching, and profile
    generation. This is the class that ``DriverFactory`` interacts with.
  - ``CapabilityCache`` handles persistent storage (injected via dependency).
"""

import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.config_reader import ConfigReader
from core.adb_utility import ADBUtility, ADBDeviceOfflineError
from core.apk_installer import DeviceNotConnectedError
from core.capability_cache import CapabilityCache
from utils.logger import get_logger


class DeviceDiscoveryService:
    """Service for discovering Android devices and collecting their properties.

    Every public method is stateless — results are not cached here.
    Caching is handled by ``DeviceCapabilityManager`` via ``CapabilityCache``.
    """

    def __init__(
        self,
        config: Optional[ConfigReader] = None,
        adb: Optional[ADBUtility] = None,
    ) -> None:
        self._config = config or ConfigReader()
        self._adb = adb or ADBUtility(self._config)
        self._logger = get_logger(__name__)

    # ------------------------------------------------------------------
    # Device discovery
    # ------------------------------------------------------------------

    def discover_devices(self) -> List[Dict[str, str]]:
        """Discover all currently connected Android devices via ``adb devices -l``.

        Production-grade filtering:
          - Executes ``adb devices -l`` (long form, with transport info).
          - Ignores ``offline`` and ``unauthorized`` devices.
          - De-duplicates emulator transport duplicates.
          - Returns only devices whose status is ``device`` (ready).

        Returns:
            List of device dicts with at minimum ``udid`` and ``status``,
            plus any ``adb devices -l`` key:value pairs (model, device, ...).
        """
        self._logger.info("Searching connected devices (adb devices -l)...")
        try:
            devices = self._adb.get_connected_devices()
        except Exception as exc:
            self._logger.error(f"adb devices invocation failed: {exc}")
            devices = []

        online_devices: List[Dict[str, str]] = []
        seen_udids: set[str] = set()
        for d in devices:
            status = d.get("status", "")
            udid = d.get("udid", "")
            if status != "device":
                self._logger.info(
                    f"  Skipping device {udid or '?'} (status='{status}')"
                )
                continue
            if udid and udid in seen_udids:
                self._logger.debug(f"  De-duplicating emulator entry: {udid}")
                continue
            if udid:
                seen_udids.add(udid)
            online_devices.append(d)

        if online_devices:
            for d in online_devices:
                self._logger.info(
                    f"  Found {d.get('model', 'unknown')} "
                    f"| UDID {d.get('udid', '?')} "
                    f"| status={d.get('status')}"
                )
        else:
            self._logger.warning("No online (status='device') devices discovered")

        self._logger.info(
            f"Discovered {len(online_devices)} online device(s) "
            f"out of {len(devices)} connected"
        )
        return online_devices

    def is_device_connected(self, device_udid: str) -> bool:
        """Check if a specific device is connected and online."""
        return self._adb.is_device_online(device_udid)

    def discover_with_retry(
        self,
        retries: int = 5,
        interval: Optional[float] = None,
    ) -> List[Dict[str, str]]:
        """Retry device discovery until at least one device is online.

        Args:
            retries: Maximum number of discovery attempts (default 5).
            interval: Seconds between attempts. Defaults to
                ``config.device.discovery_interval`` or 2.0s.

        Returns:
            List of online devices (non-empty when successful).

        Raises:
            DeviceNotConnectedError: If no device becomes available after
                all retries, with a detailed diagnostic message.
        """
        import time

        if interval is None:
            interval = float(self._config.get("device.discovery_interval", 2.0))
        attempts = max(1, int(retries))

        last_devices: List[Dict[str, str]] = []
        for attempt in range(1, attempts + 1):
            self._logger.info(f"Device discovery attempt {attempt}/{attempts}...")
            last_devices = self.discover_devices()
            if last_devices:
                return last_devices
            if attempt < attempts:
                self._logger.info(
                    f"No device yet — retrying in {interval:.1f}s "
                    f"(attempt {attempt}/{attempts})"
                )
                time.sleep(interval)

        raise DeviceNotConnectedError(self._build_no_device_error())

    def select_device(
        self, requested_udid: Optional[str] = None
    ) -> Dict[str, str]:
        """Select a device, optionally preferring a requested UDID.

        Selection order:
          1. If ``requested_udid`` is provided and online, return it.
          2. Otherwise return the first online device.

        Args:
            requested_udid: UDID explicitly requested by the caller.

        Returns:
            The selected device dict (with at least ``udid``).

        Raises:
            DeviceNotConnectedError: If the requested device is not online,
                or no device is available at all (with diagnostics).
        """
        devices = self.discover_devices()
        if not devices:
            raise DeviceNotConnectedError(self._build_no_device_error())

        if requested_udid:
            for d in devices:
                if d.get("udid") == requested_udid:
                    self._logger.info(
                        f"Selected device: {d.get('model', 'unknown')} "
                        f"| UDID {requested_udid}"
                    )
                    return d
            raise DeviceNotConnectedError(
                self._build_device_not_online_error(requested_udid, devices)
            )

        selected = devices[0]
        self._logger.info(
            f"Selected device: {selected.get('model', 'unknown')} "
            f"| UDID {selected.get('udid', '?')}"
        )
        return selected

    # ------------------------------------------------------------------
    # Diagnostic error builders
    # ------------------------------------------------------------------

    def _raw_adb_output(self) -> str:
        """Return the raw ``adb devices -l`` output for diagnostics."""
        try:
            _rc, stdout, stderr = self._adb._run_cmd(["devices", "-l"], timeout=10)
            return stdout + (f"\n[stderr]\n{stderr}" if stderr else "")
        except Exception as exc:
            return f"<adb devices invocation failed: {exc}>"

    def _environment_snapshot(self) -> str:
        """Collect environment information for troubleshooting."""
        import os as _os

        lines = []
        for var in ("ANDROID_SDK_ROOT", "ANDROID_HOME", "JAVA_HOME", "PATH"):
            val = _os.environ.get(var, "<not set>")
            lines.append(f"  {var} = {val}")
        return "\n".join(lines)

    def _build_no_device_error(self) -> str:
        """Build a meaningful error when no device is connected."""
        troubleshooting = (
            "Troubleshooting steps:\n"
            "  1. Connect an Android device via USB (or start an emulator).\n"
            "  2. Enable Developer Options -> USB Debugging on the device.\n"
            "  3. Authorise the computer (accept the RSA fingerprint prompt).\n"
            "  4. Run `adb kill-server && adb start-server` then `adb devices`.\n"
            "  5. Verify ANDROID_SDK_ROOT / ANDROID_HOME point to a valid SDK.\n"
            "  6. Install platform-tools: `sdkmanager \"platform-tools\"`.\n"
            "  7. For emulators: start one with `emulator -avd <name>`."
        )
        return (
            "No connected Android device was detected after retries.\n\n"
            f"adb devices -l output:\n{self._raw_adb_output()}\n\n"
            f"Environment:\n{self._environment_snapshot()}\n\n"
            f"{troubleshooting}"
        )

    def _build_device_not_online_error(
        self,
        requested_udid: str,
        online_devices: List[Dict[str, str]],
    ) -> str:
        """Build a meaningful error when a requested device is not online."""
        online = ", ".join(d.get("udid", "?") for d in online_devices) or "none"
        return (
            f"Requested device '{requested_udid}' is not connected or not "
            f"authorised (status != 'device').\n"
            f"Online devices: {online}\n\n"
            f"adb devices -l output:\n{self._raw_adb_output()}\n\n"
            f"Environment:\n{self._environment_snapshot()}\n\n"
            "Troubleshooting steps:\n"
            "  1. Confirm the UDID matches `adb devices` output exactly.\n"
            "  2. Authorise USB debugging on the device.\n"
            "  3. Re-plug the USB cable / restart adb server."
        )


    def get_first_available_device(self) -> Optional[str]:
        """Return the UDID of the first online device.

        Useful for ``create_driver()`` when no UDID is specified.
        """
        devices = self.discover_devices()
        if devices:
            return devices[0].get("udid")
        return None

    # ------------------------------------------------------------------
    # Device property collection
    # ------------------------------------------------------------------

    def collect_device_properties(self, device_udid: str) -> Dict[str, str]:
        """Collect all relevant device properties via ADB.

        This is the **only** place where ADB shell commands are issued
        for capability discovery. The result is cached by the calling
        ``DeviceCapabilityManager``.

        Args:
            device_udid: Target device.

        Returns:
            Dict of raw device properties.
        """
        self._logger.info(f"Collecting device properties for {device_udid}")

        props: Dict[str, str] = {
            "udid": device_udid,
            "deviceName": self._adb.get_device_name(device_udid),
            "platformName": "Android",
            "platformVersion": self._adb.get_android_version(device_udid),
            "manufacturer": self._adb.get_device_manufacturer(device_udid),
            "model": self._adb.get_device_model(device_udid),
            "apiLevel": self._adb.get_api_level(device_udid),
            "screenResolution": self._adb.get_screen_resolution(device_udid),
            "screenDensity": self._adb.get_screen_density(device_udid),
            "locale": self._adb.get_device_locale(device_udid),
            "automationName": "UiAutomator2",
        }

        # Determine orientation (best-effort)
        try:
            orientation = self._adb.get_device_property(
                device_udid, "gsm.orientation"
            )
            props["orientation"] = orientation if orientation else "PORTRAIT"
        except Exception:
            props["orientation"] = "PORTRAIT"

        self._logger.info(
            f"Device properties collected for {device_udid}: "
            f"model={props.get('model')}, "
            f"Android={props.get('platformVersion')}, "
            f"API={props.get('apiLevel')}, "
            f"screen={props.get('screenResolution')}"
        )
        return props

    # ------------------------------------------------------------------
    # Capability profile generation
    # ------------------------------------------------------------------

    def generate_capability_profile(
        self,
        device_properties: Dict[str, str],
        app_package: Optional[str] = None,
        app_activity: Optional[str] = None,
        app_path: Optional[str] = None,
        no_reset: bool = True,
        full_reset: bool = False,
    ) -> Dict[str, Any]:
        """Generate a complete Appium desired capabilities dict from device properties.

        This is the **single source of truth** for translating raw device
        properties into Appium-compatible capabilities.

        Args:
            device_properties: Raw device properties (from ``collect_device_properties``).
            app_package: App package name (overrides config default).
            app_activity: App activity name (overrides config default).
            app_path: APK path (overrides config default).
            no_reset: Whether to preserve app state between sessions.
            full_reset: Whether to fully reset the app on each session.

        Returns:
            Appium-compatible capabilities dict with W3C ``appium:`` prefix keys.
        """
        caps: Dict[str, Any] = {
            # Platform
            "platformName": "Android",
            "appium:platformVersion": device_properties.get("platformVersion", "12.0"),
            "appium:deviceName": device_properties.get("deviceName", device_properties.get("udid", "Android")),
            "appium:udid": device_properties.get("udid", ""),
            "appium:automationName": device_properties.get("automationName", "UiAutomator2"),

            # App
            "appium:appPackage": app_package or self._config.get("app.package", "com.swaglabsmobileapp"),
            "appium:appActivity": app_activity or self._config.get("app.activity", ".MainActivity"),
            "appium:app": app_path or self._resolve_apk_path(
                self._config.get("app.path", "apps/sauce-labs-demo.apk")
            ),

            # Session
            "appium:noReset": no_reset,
            "appium:fullReset": full_reset,
            "appium:newCommandTimeout": self._config.get("appium.command_timeout", 60),
            "appium:autoGrantPermissions": True,

            # Performance & stability
            "appium:disableIdLocatorAutocompletion": True,
            "appium:disableWindowAnimation": True,
            "appium:ignoreHiddenApiPolicyError": True,
            "appium:ensureWebviewsHavePages": True,

            # Timeouts (generous for real devices)
            "appium:androidInstallTimeout": 200000,
            "appium:adbExecTimeout": 120000,
            "appium:appPushTimeout": 120000,
        }

        # Add device-specific metadata for reporting
        caps["device:manufacturer"] = device_properties.get("manufacturer", "")
        caps["device:model"] = device_properties.get("model", "")
        caps["device:apiLevel"] = device_properties.get("apiLevel", "")
        caps["device:screenResolution"] = device_properties.get("screenResolution", "")
        caps["device:screenDensity"] = device_properties.get("screenDensity", "")
        caps["device:locale"] = device_properties.get("locale", "")
        caps["device:orientation"] = device_properties.get("orientation", "PORTRAIT")

        self._logger.info(
            f"Capability profile generated for {device_properties.get('udid', '?')}: "
            f"{len(caps)} capabilities"
        )
        return caps

    @staticmethod
    def _resolve_apk_path(apk_path: str) -> str:
        """Resolve APK path to absolute (same logic as AndroidCapabilities).

        If the path is already absolute, returns it as-is.
        Otherwise, resolves relative to the framework root directory.

        Args:
            apk_path: APK path (absolute or relative).

        Returns:
            Absolute path to the APK file.
        """
        if os.path.isabs(apk_path):
            return apk_path
        framework_root = Path(__file__).resolve().parent.parent
        resolved = framework_root / apk_path
        return str(resolved)


class DeviceCapabilityManager:
    """Orchestrates device discovery, capability profile generation, and caching.

    This is the primary interface that ``DriverFactory`` interacts with.
    It encapsulates the entire workflow:

      1. Auto-detect connected devices (or use a specific UDID).
      2. Load existing capability profile if available (fast path).
      3. If no profile exists, discover device properties and generate one.
      4. Cache the profile for future sessions.
      5. Return ready-to-use capabilities.

    Usage::

        mgr = DeviceCapabilityManager()
        # Auto-select first device
        caps = mgr.get_capabilities()
        # Or target a specific device
        caps = mgr.get_capabilities(device_udid="9TUK5TYL7HDI8DRG")

    Thread safety:
      - The ``CapabilityCache`` is thread-safe.
      - This class does not add its own locks since the hot path
        (in-memory cache read) is fast enough.
    """

    def __init__(
        self,
        config: Optional[ConfigReader] = None,
        adb: Optional[ADBUtility] = None,
        cache: Optional[CapabilityCache] = None,
    ) -> None:
        self._config = config or ConfigReader()
        self._adb = adb or ADBUtility(self._config)
        self._cache = cache or CapabilityCache(self._config)
        self._discovery = DeviceDiscoveryService(self._config, self._adb)
        self._logger = get_logger(__name__)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_capabilities(
        self,
        device_udid: Optional[str] = None,
        force_refresh: bool = False,
        app_package: Optional[str] = None,
        app_activity: Optional[str] = None,
        app_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get Appium capabilities for a device.

        If *device_udid* is ``None``, the first available online device is used.

        Args:
            device_udid: Target device UDID. If None, auto-selects.
            force_refresh: If True, re-discover device properties even if cached.
            app_package: Override app package name.
            app_activity: Override app activity.
            app_path: Override APK path.

        Returns:
            Appium capabilities dict.

        Raises:
            RuntimeError: If no devices are connected (when *device_udid* is None).
            DeviceNotConnectedError: If the specified device is not found.
        """
        # Resolve device UDID
        udid = device_udid
        if not udid:
            udid = self._discovery.get_first_available_device()
            if not udid:
                raise RuntimeError(
                    "No Android devices detected. "
                    "Connect a device or start an emulator first."
                )
            self._logger.info(f"Auto-selected device: {udid}")

        # Check if device is online
        if not self._discovery.is_device_connected(udid):
            from core.adb_utility import ADBDeviceOfflineError

            raise ADBDeviceOfflineError(
                f"Device {udid} is not connected or not authorised. "
                "Check USB debugging settings."
            )

        # Fast path: load cached profile
        if not force_refresh:
            cached_profile = self._cache.load_profile(udid)
            if cached_profile is not None:
                self._logger.info(f"Capabilities loaded from cache for {udid}")
                return self._apply_overrides(cached_profile, app_package, app_activity, app_path)

        # Slow path: discover and generate
        self._logger.info(f"Discovering device properties for {udid}...")
        properties = self._discovery.collect_device_properties(udid)
        if not properties:
            raise RuntimeError(f"Failed to collect device properties for {udid}")

        no_reset = self._config.get("device.no_reset", True)
        full_reset = self._config.get("device.full_reset", False)

        profile = self._discovery.generate_capability_profile(
            device_properties=properties,
            app_package=app_package,
            app_activity=app_activity,
            app_path=app_path,
            no_reset=no_reset,
            full_reset=full_reset,
        )

        # Cache for future sessions
        self._cache.save_profile(udid, profile)
        self._logger.info(f"New capability profile generated and cached for {udid}")

        return profile

    def get_capabilities_for_all_devices(
        self,
        app_package: Optional[str] = None,
        app_activity: Optional[str] = None,
        app_path: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Get capabilities for **all** currently connected devices.

        Useful for parallel execution across multiple real devices.

        Returns:
            List of capability dicts, one per connected device.
        """
        devices = self._discovery.discover_devices()
        if not devices:
            self._logger.warning("No connected devices found")
            return []

        capabilities: List[Dict[str, Any]] = []
        for device in devices:
            udid = device.get("udid", "")
            if udid:
                try:
                    caps = self.get_capabilities(
                        device_udid=udid,
                        app_package=app_package,
                        app_activity=app_activity,
                        app_path=app_path,
                    )
                    capabilities.append(caps)
                except Exception as exc:
                    self._logger.error(
                        f"Failed to get capabilities for {udid}: {exc}"
                    )

        self._logger.info(
            f"Capabilities prepared for {len(capabilities)}/{len(devices)} device(s)"
        )
        return capabilities

    # ------------------------------------------------------------------
    # Cache management
    # ------------------------------------------------------------------

    def refresh_capabilities(
        self, device_udid: str
    ) -> Dict[str, Any]:
        """Force re-discovery and re-caching for a specific device.

        Equivalent to ``get_capabilities(device_udid, force_refresh=True)``.
        """
        return self.get_capabilities(device_udid=device_udid, force_refresh=True)

    def invalidate_cache(self, device_udid: Optional[str] = None) -> None:
        """Invalidate cached capabilities.

        Args:
            device_udid: Specific device, or ``None`` to invalidate all.
        """
        if device_udid:
            self._cache.invalidate(device_udid)
            self._logger.info(f"Capability cache invalidated for {device_udid}")
        else:
            self._cache.invalidate_all()
            self._logger.info("All capability caches invalidated")

    def list_cached_devices(self) -> List[str]:
        """List all device UDIDs that have cached capability profiles."""
        return self._cache.list_cached_devices()

    def get_cached_profile_path(self, device_udid: str) -> Optional[str]:
        """Get the filesystem path to a device's cached profile.

        Returns ``None`` if the profile does not exist.
        """
        cache_dir = self._cache.profile_directory
        safe_name = device_udid.replace(":", "_").replace("/", "_")
        path = Path(cache_dir) / f"{safe_name}.json"
        if path.is_file():
            return str(path)
        return None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _apply_overrides(
        self,
        profile: Dict[str, Any],
        app_package: Optional[str] = None,
        app_activity: Optional[str] = None,
        app_path: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Apply runtime overrides to a loaded capability profile.

        This allows ``DriverFactory`` to override app settings without
        modifying the cached profile.
        """
        if app_package:
            profile["appium:appPackage"] = app_package
        if app_activity:
            profile["appium:appActivity"] = app_activity
        if app_path:
            profile["appium:app"] = self._discovery._resolve_apk_path(app_path)
        else:
            # Resolve relative APK paths in cached profiles to absolute
            current_app = profile.get("appium:app", "")
            if current_app and not os.path.isabs(current_app):
                profile["appium:app"] = self._discovery._resolve_apk_path(current_app)

        # Apply noReset/fullReset from config at runtime
        no_reset = self._config.get("device.no_reset")
        if no_reset is not None:
            profile["appium:noReset"] = no_reset
        full_reset = self._config.get("device.full_reset")
        if full_reset is not None:
            profile["appium:fullReset"] = full_reset

        return profile
