"""
App Installation Cache — thread-safe, per-device installation state tracker.

Ensures that the APK installation check runs **at most once per device**
per test session, regardless of how many test cases execute.

Design decisions:
  - Singleton pattern with per-device state using a dict keyed by device UDID.
  - Thread-safe via ``threading.Lock`` for concurrent test execution (pytest-xdist).
  - NOT a global module-level variable — it is a managed singleton that can be
    reset on demand (e.g. when a new session starts).
  - Each device has independent state; Device A and Device B do not interfere.

Cache states per device:
  - ``NOT_CHECKED``   → installation has not been evaluated yet
  - ``INSTALLED``     → the correct APK version is present on the device
  - ``INSTALL_FAILED`` → installation was attempted but failed
"""

import threading
from enum import Enum, auto
from typing import Dict, Optional


class InstallState(Enum):
    """Installation state for a single device."""

    NOT_CHECKED = auto()
    INSTALLED = auto()
    INSTALL_FAILED = auto()


class AppInstallationCache:
    """Thread-safe singleton cache for APK installation state per device.

    Usage::

        cache = AppInstallationCache.get_instance()
        cache.mark_installed("R58N51XXXXX")
        if cache.get_state("R58N51XXXXX") == InstallState.INSTALLED:
            # skip installation
    """

    _instance: Optional["AppInstallationCache"] = None
    _lock: threading.Lock = threading.Lock()

    def __init__(self) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        # Per-device state: {udid: InstallState}
        self._state: Dict[str, InstallState] = {}
        # Per-device version info: {udid: {"versionName": ..., "versionCode": ...}}
        self._version_info: Dict[str, Dict[str, str]] = {}
        # Synchronisation lock
        self._cache_lock = threading.Lock()

    # ------------------------------------------------------------------
    # Singleton
    # ------------------------------------------------------------------

    @staticmethod
    def get_instance() -> "AppInstallationCache":
        """Return the singleton cache instance."""
        if AppInstallationCache._instance is None:
            with AppInstallationCache._lock:
                if AppInstallationCache._instance is None:
                    AppInstallationCache._instance = AppInstallationCache()
        return AppInstallationCache._instance

    # ------------------------------------------------------------------
    # State management
    # ------------------------------------------------------------------

    def get_state(self, device_udid: str) -> InstallState:
        """Return the current installation state for *device_udid*.

        Returns ``NOT_CHECKED`` if the device has never been evaluated.
        """
        with self._cache_lock:
            return self._state.get(device_udid, InstallState.NOT_CHECKED)

    def mark_installed(self, device_udid: str) -> None:
        """Record that the APK is correctly installed on *device_udid*."""
        with self._cache_lock:
            self._state[device_udid] = InstallState.INSTALLED

    def mark_failed(self, device_udid: str) -> None:
        """Record that APK installation failed on *device_udid*."""
        with self._cache_lock:
            self._state[device_udid] = InstallState.INSTALL_FAILED

    def is_installed(self, device_udid: str) -> bool:
        """Return True if APK was already verified as installed."""
        return self.get_state(device_udid) == InstallState.INSTALLED

    def is_failed(self, device_udid: str) -> bool:
        """Return True if a previous installation attempt failed."""
        return self.get_state(device_udid) == InstallState.INSTALL_FAILED

    def needs_installation(self, device_udid: str) -> bool:
        """Return True if installation has not been completed for this device.

        This is the main method used by the APKInstallationManager to decide
        whether to run the full version-check-and-install logic.
        """
        state = self.get_state(device_udid)
        return state in (InstallState.NOT_CHECKED, InstallState.INSTALL_FAILED)

    # ------------------------------------------------------------------
    # Version info cache
    # ------------------------------------------------------------------

    def set_version_info(
        self, device_udid: str, version_info: Dict[str, str]
    ) -> None:
        """Cache the version info for a device.

        Args:
            device_udid: Target device.
            version_info: Dict with keys ``versionName`` and ``versionCode``.
        """
        with self._cache_lock:
            self._version_info[device_udid] = dict(version_info)

    def get_version_info(self, device_udid: str) -> Dict[str, str]:
        """Return the cached version info for a device.

        Returns an empty dict if not cached.
        """
        with self._cache_lock:
            return dict(self._version_info.get(device_udid, {}))

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Clear all cached state — used between sessions or for testing."""
        with self._cache_lock:
            self._state.clear()
            self._version_info.clear()

    def reset_device(self, device_udid: str) -> None:
        """Clear state for a single device."""
        with self._cache_lock:
            self._state.pop(device_udid, None)
            self._version_info.pop(device_udid, None)

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    @property
    def tracked_devices(self) -> int:
        """Number of devices with any tracked state."""
        with self._cache_lock:
            return len(self._state)

    def get_all_states(self) -> Dict[str, InstallState]:
        """Return a snapshot of all device states."""
        with self._cache_lock:
            return dict(self._state)
