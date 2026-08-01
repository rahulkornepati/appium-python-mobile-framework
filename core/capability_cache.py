"""
Capability Cache — in-memory + file-based caching for device capability profiles.

Ensures that device discovery (costly ADB commands) runs **at most once**
per device between test sessions. Profiles are persisted as JSON files in
``config/capabilities/devices/<udid>.json`` so they survive process restarts.

Design decisions:
  - Two-tier cache: fast in-memory dict + persistent JSON files.
  - Thread-safe via ``threading.Lock`` for parallel test execution.
  - Profiles are loaded lazily on first access and refreshed only when
    explicitly requested or when a new device is detected.
  - The profile directory is configurable via ``ConfigReader``.
"""

import json
import os
import threading
from pathlib import Path
from typing import Any, Dict, Optional

from config.config_reader import ConfigReader
from utils.logger import get_logger


class CapabilityCache:
    """Two-tier cache for device capability profiles.

    Usage::

        cache = CapabilityCache()
        # Load an existing profile
        profile = cache.load_profile("R58N51XXXXX")
        # Save a newly generated profile
        cache.save_profile("R58N51XXXXX", capabilities_dict)
        # Refresh from device (force re-read)
        cache.invalidate("R58N51XXXXX")
    """

    def __init__(
        self,
        config: Optional[ConfigReader] = None,
        profile_dir: Optional[str] = None,
    ) -> None:
        self._config = config or ConfigReader()
        self._logger = get_logger(__name__)

        # Resolve profile directory
        if profile_dir:
            self._profile_dir = Path(profile_dir)
        else:
            # Default: config/capabilities/devices/
            framework_root = Path(__file__).resolve().parent.parent
            self._profile_dir = framework_root / "config" / "capabilities" / "devices"

        self._profile_dir.mkdir(parents=True, exist_ok=True)
        self._logger.info(f"Capability cache directory: {self._profile_dir}")

        # In-memory cache: {udid: dict}
        self._memory_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_lock = threading.Lock()

    # ------------------------------------------------------------------
    # Profile path helpers
    # ------------------------------------------------------------------

    def _profile_path(self, device_udid: str) -> Path:
        """Return the filesystem path for a device's profile JSON.

        Uses a sanitised filename to avoid issues with special characters
        in UDIDs (e.g. colons in emulator UDIDs like ``emulator-5554``).
        """
        safe_name = device_udid.replace(":", "_").replace("/", "_")
        return self._profile_dir / f"{safe_name}.json"

    def profile_exists(self, device_udid: str) -> bool:
        """Check if a profile file exists for the given device."""
        return self._profile_path(device_udid).is_file()

    # ------------------------------------------------------------------
    # Load
    # ------------------------------------------------------------------

    def load_profile(self, device_udid: str) -> Optional[Dict[str, Any]]:
        """Load a capability profile for a device.

        Priority:
          1. In-memory cache (fastest).
          2. Profile JSON file on disk (persists across restarts).

        Returns:
            The profile dict, or ``None`` if not found.
        """
        # 1. Check in-memory cache
        with self._cache_lock:
            cached = self._memory_cache.get(device_udid)
            if cached is not None:
                self._logger.debug(
                    f"Capability profile for {device_udid} loaded from memory cache"
                )
                return dict(cached)  # return a copy

        # 2. Check persistent file
        profile_path = self._profile_path(device_udid)
        if not profile_path.is_file():
            self._logger.info(f"No capability profile found for {device_udid}")
            return None

        try:
            with profile_path.open("r", encoding="utf-8") as fh:
                profile = json.load(fh)

            # Populate in-memory cache
            with self._cache_lock:
                self._memory_cache[device_udid] = dict(profile)

            self._logger.info(
                f"Capability profile for {device_udid} loaded from {profile_path}"
            )
            return profile

        except (json.JSONDecodeError, OSError) as exc:
            self._logger.error(
                f"Failed to load capability profile for {device_udid}: {exc}"
            )
            return None

    def load_all_profiles(self) -> Dict[str, Dict[str, Any]]:
        """Load all profiles from the persistent directory.

        Reads the actual UDID from inside each profile JSON file rather than
        trying to reverse-engineer it from the filename (which uses a safe-name
        mapping that is lossy for UDIDs containing underscores).

        Returns:
            Dict mapping ``udid`` → capability profile.
        """
        profiles: Dict[str, Dict[str, Any]] = {}
        if not self._profile_dir.is_dir():
            return profiles

        for profile_file in sorted(self._profile_dir.glob("*.json")):
            if profile_file.name == "__init__.py":
                continue
            try:
                with profile_file.open("r", encoding="utf-8") as fh:
                    profile = json.load(fh)
                # The UDID is stored inside the profile under 'udid'
                udid = profile.get("udid") or profile.get("appium:udid") or ""
                if udid:
                    # Populate in-memory cache
                    with self._cache_lock:
                        self._memory_cache[udid] = dict(profile)
                    profiles[udid] = profile
            except (json.JSONDecodeError, OSError) as exc:
                self._logger.warning(
                    f"Failed to load profile from {profile_file}: {exc}"
                )

        return profiles

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------

    def save_profile(
        self, device_udid: str, profile: Dict[str, Any]
    ) -> bool:
        """Save a capability profile to both in-memory cache and persistent file.

        Args:
            device_udid: Target device.
            profile: Capability profile dict.

        Returns:
            True if the profile was saved successfully.
        """
        # Update in-memory cache
        with self._cache_lock:
            self._memory_cache[device_udid] = dict(profile)

        # Write to persistent file
        profile_path = self._profile_path(device_udid)
        try:
            with profile_path.open("w", encoding="utf-8") as fh:
                json.dump(profile, fh, indent=2, default=str)
            self._logger.info(
                f"Capability profile saved for {device_udid} → {profile_path}"
            )
            return True
        except OSError as exc:
            self._logger.error(
                f"Failed to save capability profile for {device_udid}: {exc}"
            )
            return False

    # ------------------------------------------------------------------
    # Invalidation / Refresh
    # ------------------------------------------------------------------

    def invalidate(self, device_udid: str) -> None:
        """Remove the cached profile for a device.

        The next call to ``load_profile`` will return ``None``, forcing
        the caller to regenerate the profile.
        """
        with self._cache_lock:
            self._memory_cache.pop(device_udid, None)

        profile_path = self._profile_path(device_udid)
        if profile_path.is_file():
            try:
                profile_path.unlink()
                self._logger.info(f"Capability profile deleted for {device_udid}")
            except OSError as exc:
                self._logger.warning(
                    f"Failed to delete capability profile for {device_udid}: {exc}"
                )

    def invalidate_all(self) -> None:
        """Remove ALL cached profiles (memory + disk).

        Use with caution — this forces full re-discovery on the next run.
        """
        with self._cache_lock:
            self._memory_cache.clear()

        count = 0
        for profile_file in self._profile_dir.glob("*.json"):
            try:
                profile_file.unlink()
                count += 1
            except OSError:
                pass

        self._logger.info(f"Invalidated {count} capability profile(s)")

    # ------------------------------------------------------------------
    # Introspection
    # ------------------------------------------------------------------

    @property
    def cached_device_count(self) -> int:
        """Number of devices with cached profiles (memory only)."""
        with self._cache_lock:
            return len(self._memory_cache)

    def list_cached_devices(self) -> list[str]:
        """Return UDIDs of all devices with persistent profiles.

        Reads the actual UDID from inside each profile JSON file rather than
        reverse-engineering it from the filename (which uses a lossy safe-name
        mapping for UDIDs containing underscores).
        """
        if not self._profile_dir.is_dir():
            return []
        udids: list[str] = []
        for profile_file in sorted(self._profile_dir.glob("*.json")):
            if profile_file.name == "__init__.py":
                continue
            try:
                with profile_file.open("r", encoding="utf-8") as fh:
                    profile = json.load(fh)
                udid = profile.get("udid") or profile.get("appium:udid") or ""
                if udid:
                    udids.append(udid)
            except (json.JSONDecodeError, OSError):
                udids.append(profile_file.stem)  # fallback to filename
        return sorted(udids)

    @property
    def profile_directory(self) -> str:
        """Return the profile directory path (for reporting)."""
        return str(self._profile_dir)
