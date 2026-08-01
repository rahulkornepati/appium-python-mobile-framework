"""
Unit tests for Automatic Device Capability Discovery components.

Tests cover:
  - CapabilityCache (two-tier in-memory + file-based cache)
  - DeviceDiscoveryService (device property collection)
  - DeviceCapabilityManager (orchestration)

These are **unit tests** that use mocked ADB and filesystem operations.
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from core.adb_utility import ADBError, ADBUtility
from core.capability_cache import CapabilityCache
from core.device_discovery_service import (
    DeviceCapabilityManager,
    DeviceDiscoveryService,
)


# =============================================================================
# CapabilityCache Tests
# =============================================================================


class TestCapabilityCache:
    """Tests for the two-tier capability cache."""

    @pytest.fixture
    def temp_profile_dir(self):
        """Create a temporary directory for profile storage."""
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def cache(self, temp_profile_dir):
        """Create a CapabilityCache using the temp directory."""
        return CapabilityCache(profile_dir=temp_profile_dir)

    def test_new_device_has_no_profile(self, cache):
        """A device that has never been profiled should return None."""
        profile = cache.load_profile("unknown_device")
        assert profile is None

    def test_save_and_load_profile(self, cache):
        """A saved profile should be retrievable."""
        profile = {
            "udid": "device_test",
            "platformName": "Android",
            "platformVersion": "14",
            "model": "Pixel 7",
        }
        saved = cache.save_profile("device_test", profile)
        assert saved is True

        loaded = cache.load_profile("device_test")
        assert loaded is not None
        assert loaded["udid"] == "device_test"
        assert loaded["platformVersion"] == "14"

    def test_profile_persists_to_disk(self, cache, temp_profile_dir):
        """Profiles should be written to disk as JSON files."""
        profile = {"udid": "device_test", "platformName": "Android"}
        cache.save_profile("device_test", profile)

        profile_path = Path(temp_profile_dir) / "device_test.json"
        assert profile_path.is_file()

        with profile_path.open("r") as f:
            data = json.load(f)
        assert data["udid"] == "device_test"

    def test_invalidate_removes_profile(self, cache):
        """Invalidating a device should remove it from memory and disk."""
        profile = {"udid": "device_test"}
        cache.save_profile("device_test", profile)
        assert cache.load_profile("device_test") is not None

        cache.invalidate("device_test")
        assert cache.load_profile("device_test") is None

    def test_invalidate_all_removes_all_profiles(self, cache):
        """Invalidating all should clear everything."""
        cache.save_profile("device_a", {"udid": "device_a"})
        cache.save_profile("device_b", {"udid": "device_b"})
        assert cache.cached_device_count >= 1

        cache.invalidate_all()
        assert cache.load_profile("device_a") is None
        assert cache.load_profile("device_b") is None

    def test_emulator_udid_sanitization(self, cache, temp_profile_dir):
        """Emulator UDIDs like 'emulator-5554' should be saved correctly."""
        profile = {"udid": "emulator-5554", "platformName": "Android"}
        cache.save_profile("emulator-5554", profile)

        # The file should exist without any sanitization (no colons to replace)
        profile_path = Path(temp_profile_dir) / "emulator-5554.json"
        assert profile_path.is_file()

        loaded = cache.load_profile("emulator-5554")
        assert loaded is not None
        assert loaded["udid"] == "emulator-5554"

    def test_list_cached_devices(self, cache):
        """list_cached_devices should return all profiled device UDIDs."""
        cache.save_profile("device_a", {"udid": "device_a"})
        cache.save_profile("device_b", {"udid": "device_b"})
        devices = cache.list_cached_devices()
        assert "device_a" in devices
        assert "device_b" in devices

    def test_load_all_profiles(self, cache):
        """load_all_profiles should return all device profiles."""
        cache.save_profile("device_a", {"udid": "device_a", "platformName": "Android"})
        cache.save_profile("device_b", {"udid": "device_b", "platformName": "Android"})
        all_profiles = cache.load_all_profiles()
        assert len(all_profiles) == 2
        assert "device_a" in all_profiles
        assert "device_b" in all_profiles

    def test_thread_safety(self, cache):
        """Concurrent access should be safe."""
        import threading

        errors = []

        def writer(device_id: str):
            try:
                for _ in range(50):
                    cache.save_profile(device_id, {"udid": device_id, "count": _})
                    cache.load_profile(device_id)
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=writer, args=(f"dev_{i}",))
            for i in range(5)
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Thread safety errors: {errors}"


# =============================================================================
# DeviceDiscoveryService Tests (mocked ADB)
# =============================================================================


class TestDeviceDiscoveryService:
    """Tests for DeviceDiscoveryService with mocked ADB."""

    @pytest.fixture
    def mock_adb(self):
        """Create a mocked ADBUtility."""
        return MagicMock(spec=ADBUtility)

    @pytest.fixture
    def service(self, mock_adb):
        """Create a DeviceDiscoveryService with mocked ADB."""
        return DeviceDiscoveryService(adb=mock_adb)

    def test_discover_devices_returns_online_only(self, service, mock_adb):
        """Only devices with status 'device' should be returned."""
        mock_adb.get_connected_devices.return_value = [
            {"udid": "device1", "status": "device"},
            {"udid": "device2", "status": "offline"},
            {"udid": "device3", "status": "unauthorized"},
        ]
        devices = service.discover_devices()
        assert len(devices) == 1
        assert devices[0]["udid"] == "device1"

    def test_discover_devices_empty(self, service, mock_adb):
        """When no devices are connected, an empty list should be returned."""
        mock_adb.get_connected_devices.return_value = []
        devices = service.discover_devices()
        assert devices == []

    def test_is_device_connected(self, service, mock_adb):
        """is_device_connected should delegate to ADB."""
        mock_adb.is_device_online.return_value = True
        assert service.is_device_connected("device_test") is True

        mock_adb.is_device_online.return_value = False
        assert service.is_device_connected("device_test") is False

    def test_get_first_available_device(self, service, mock_adb):
        """get_first_available_device should return the first online device's UDID."""
        mock_adb.get_connected_devices.return_value = [
            {"udid": "device1", "status": "device"},
            {"udid": "device2", "status": "device"},
        ]
        udid = service.get_first_available_device()
        assert udid == "device1"

    def test_get_first_available_device_none(self, service, mock_adb):
        """When no devices are connected, None should be returned."""
        mock_adb.get_connected_devices.return_value = []
        udid = service.get_first_available_device()
        assert udid is None

    def test_collect_device_properties(self, service, mock_adb):
        """Device properties should be collected via ADB calls."""
        # Set up mock ADB property responses
        mock_adb.get_device_name.return_value = "Pixel_7"
        mock_adb.get_android_version.return_value = "14"
        mock_adb.get_device_manufacturer.return_value = "Google"
        mock_adb.get_device_model.return_value = "Pixel 7"
        mock_adb.get_api_level.return_value = "34"
        mock_adb.get_screen_resolution.return_value = "1080x2400"
        mock_adb.get_screen_density.return_value = "440"
        mock_adb.get_device_locale.return_value = "en-US"
        mock_adb.get_device_property.return_value = ""

        props = service.collect_device_properties("device_test")

        assert props["udid"] == "device_test"
        assert props["platformName"] == "Android"
        assert props["platformVersion"] == "14"
        assert props["manufacturer"] == "Google"
        assert props["model"] == "Pixel 7"
        assert props["apiLevel"] == "34"
        assert props["screenResolution"] == "1080x2400"
        assert props["screenDensity"] == "440"
        assert props["locale"] == "en-US"
        assert props["automationName"] == "UiAutomator2"

    def test_generate_capability_profile(self, service):
        """Generated profile should contain all required Appium capabilities."""
        device_properties = {
            "udid": "device_test",
            "deviceName": "Pixel 7",
            "platformName": "Android",
            "platformVersion": "14",
            "manufacturer": "Google",
            "model": "Pixel 7",
            "apiLevel": "34",
            "screenResolution": "1080x2400",
            "screenDensity": "440",
            "locale": "en-US",
            "orientation": "PORTRAIT",
            "automationName": "UiAutomator2",
        }

        profile = service.generate_capability_profile(device_properties)

        # Required Appium capabilities should be present
        assert profile["platformName"] == "Android"
        assert profile["appium:platformVersion"] == "14"
        assert profile["appium:udid"] == "device_test"
        assert profile["appium:automationName"] == "UiAutomator2"
        assert profile["appium:autoGrantPermissions"] is True
        assert profile["appium:noReset"] is True

        # Device metadata should be included for reporting
        assert profile["device:manufacturer"] == "Google"
        assert profile["device:model"] == "Pixel 7"
        assert profile["device:apiLevel"] == "34"
        assert profile["device:screenResolution"] == "1080x2400"


# =============================================================================
# DeviceCapabilityManager Tests
# =============================================================================


class TestDeviceCapabilityManager:
    """Tests for DeviceCapabilityManager with mocked dependencies."""

    @pytest.fixture
    def mock_adb(self):
        return MagicMock(spec=ADBUtility)

    @pytest.fixture
    def temp_profile_dir(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            yield tmpdir

    @pytest.fixture
    def cache(self, temp_profile_dir):
        return CapabilityCache(profile_dir=temp_profile_dir)

    @pytest.fixture
    def manager(self, mock_adb, cache):
        """Create a DeviceCapabilityManager with mocked ADB and temp cache."""
        return DeviceCapabilityManager(adb=mock_adb, cache=cache)

    def test_get_capabilities_auto_detects_device(self, manager, mock_adb):
        """When no UDID is given, the manager should auto-detect the first device."""
        mock_adb.get_connected_devices.return_value = [
            {"udid": "device1", "status": "device"},
        ]
        mock_adb.is_device_online.return_value = True

        # Mock property collection
        mock_adb.get_device_name.return_value = "Pixel_7"
        mock_adb.get_android_version.return_value = "14"
        mock_adb.get_device_manufacturer.return_value = "Google"
        mock_adb.get_device_model.return_value = "Pixel 7"
        mock_adb.get_api_level.return_value = "34"
        mock_adb.get_screen_resolution.return_value = "1080x2400"
        mock_adb.get_screen_density.return_value = "440"
        mock_adb.get_device_locale.return_value = "en-US"
        mock_adb.get_device_property.return_value = ""

        caps = manager.get_capabilities()

        assert caps is not None
        assert caps["appium:udid"] == "device1"
        assert caps["platformName"] == "Android"

    def test_get_capabilities_raises_when_no_device(self, manager, mock_adb):
        """When no devices are connected, a RuntimeError should be raised."""
        mock_adb.get_connected_devices.return_value = []

        with pytest.raises(RuntimeError, match="No Android devices detected"):
            manager.get_capabilities()

    def test_get_capabilities_uses_cache(self, manager, mock_adb, cache):
        """When a cached profile exists, ADB should not be called again."""
        # Save a profile first
        profile = {
            "udid": "device_test",
            "platformName": "Android",
            "appium:platformVersion": "14",
            "appium:deviceName": "Pixel 7",
            "appium:udid": "device_test",
            "appium:automationName": "UiAutomator2",
            "appium:appPackage": "com.test.app",
            "appium:appActivity": ".MainActivity",
            "appium:app": "/fake/path/app.apk",
            "appium:noReset": True,
            "appium:fullReset": False,
            "appium:newCommandTimeout": 60,
            "appium:autoGrantPermissions": True,
        }
        cache.save_profile("device_test", profile)
        mock_adb.is_device_online.return_value = True

        # Load from cache — ADB property methods should NOT be called
        caps = manager.get_capabilities(device_udid="device_test")

        assert caps["appium:udid"] == "device_test"
        assert caps["appium:platformVersion"] == "14"
        # None of the property collection methods should have been called
        mock_adb.get_device_model.assert_not_called()
        mock_adb.get_android_version.assert_not_called()

    def test_get_capabilities_force_refresh(self, manager, mock_adb, cache):
        """When force_refresh=True, properties should be collected even if cached."""
        # Save a profile
        cache.save_profile("device_test", {"udid": "device_test"})

        mock_adb.is_device_online.return_value = True
        mock_adb.get_device_name.return_value = "Pixel_8"
        mock_adb.get_android_version.return_value = "15"
        mock_adb.get_device_manufacturer.return_value = "Google"
        mock_adb.get_device_model.return_value = "Pixel 8"
        mock_adb.get_api_level.return_value = "35"
        mock_adb.get_screen_resolution.return_value = "1080x2400"
        mock_adb.get_screen_density.return_value = "440"
        mock_adb.get_device_locale.return_value = "en-US"
        mock_adb.get_device_property.return_value = ""

        caps = manager.get_capabilities(device_udid="device_test", force_refresh=True)

        assert caps["appium:platformVersion"] == "15"
        # Property methods should have been called despite cache
        mock_adb.get_android_version.assert_called_once()

    def test_get_capabilities_for_all_devices(self, manager, mock_adb, cache):
        """get_capabilities_for_all_devices should return caps for every connected device."""
        mock_adb.get_connected_devices.return_value = [
            {"udid": "device_a", "status": "device"},
            {"udid": "device_b", "status": "device"},
        ]
        mock_adb.is_device_online.return_value = True

        # Mock property collection for both devices
        mock_adb.get_device_name.side_effect = ["Device_A", "Device_B"]
        mock_adb.get_android_version.side_effect = ["14", "13"]
        mock_adb.get_device_manufacturer.return_value = "Google"
        mock_adb.get_device_model.side_effect = ["Pixel 7", "Pixel 6"]
        mock_adb.get_api_level.side_effect = ["34", "33"]
        mock_adb.get_screen_resolution.return_value = "1080x2400"
        mock_adb.get_screen_density.return_value = "440"
        mock_adb.get_device_locale.return_value = "en-US"
        mock_adb.get_device_property.return_value = ""

        all_caps = manager.get_capabilities_for_all_devices()
        assert len(all_caps) == 2

    def test_invalidate_cache_single_device(self, manager, cache):
        """Invalidating a single device should remove only its profile."""
        cache.save_profile("device_a", {"udid": "device_a"})
        cache.save_profile("device_b", {"udid": "device_b"})

        manager.invalidate_cache("device_a")
        assert cache.load_profile("device_a") is None
        assert cache.load_profile("device_b") is not None

    def test_invalidate_cache_all_devices(self, manager, cache):
        """Invalidating all devices should remove all profiles."""
        cache.save_profile("device_a", {"udid": "device_a"})
        cache.save_profile("device_b", {"udid": "device_b"})

        manager.invalidate_cache()
        assert cache.load_profile("device_a") is None
        assert cache.load_profile("device_b") is None

    def test_list_cached_devices(self, manager, cache):
        """list_cached_devices should delegate to the cache."""
        cache.save_profile("dev_a", {"udid": "dev_a"})
        cache.save_profile("dev_b", {"udid": "dev_b"})
        devices = manager.list_cached_devices()
        assert "dev_a" in devices
        assert "dev_b" in devices

    def test_get_cached_profile_path(self, manager, cache, temp_profile_dir):
        """get_cached_profile_path should return the filesystem path."""
        cache.save_profile("device_test", {"udid": "device_test"})
        path = manager.get_cached_profile_path("device_test")
        assert path is not None
        assert path.endswith("device_test.json")

    def test_get_cached_profile_path_not_found(self, manager):
        """get_cached_profile_path should return None for unknown devices."""
        path = manager.get_cached_profile_path("unknown_device")
        assert path is None


# =============================================================================
# ADBUtility Edge Case Tests
# =============================================================================


class TestADBUtilityErrors:
    """Tests for ADBUtility error handling (no real ADB required)."""

    @patch("subprocess.run")
    def test_adb_not_found(self, mock_run):
        """When ADB is not found, a descriptive error should be raised."""
        mock_run.side_effect = FileNotFoundError()

        adb = ADBUtility()

        # Temporarily force adb path to a non-existent location
        adb._adb_path = "/nonexistent/adb"

        with pytest.raises(ADBError, match="ADB executable not found"):
            adb._run_cmd(["devices"], timeout=5)

    @patch("subprocess.run")
    def test_adb_timeout(self, mock_run):
        """When ADB times out, ADBTimeoutError should be raised."""
        from subprocess import TimeoutExpired

        mock_run.side_effect = TimeoutExpired(cmd="adb", timeout=5)

        adb = ADBUtility()
        adb._adb_path = "adb"

        with pytest.raises(ADBError):
            adb._run_cmd(["devices"], timeout=5)

    def test_resolve_adb_path_from_sdk(self):
        """ADB path should be resolved from ANDROID_HOME if available."""
        # FIX(2026-08-01): EnvironmentManager resolves the SDK by checking
        # ANDROID_SDK_ROOT FIRST and this machine sets it to the real SDK, so
        # patching only ANDROID_HOME leaked the real SDK root and the real
        # adb.exe was returned.  Patching BOTH SDK vars is still insufficient
        # on machines where adb is on PATH — EnvironmentManager falls back to
        # shutil.which() and finds the real adb.  The PATH lookup is therefore
        # stubbed too so the expected fallback "adb" is deterministic.
        with patch.dict(
            os.environ,
            {"ANDROID_HOME": "/fake/sdk", "ANDROID_SDK_ROOT": "/fake/sdk"},
        ), patch("shutil.which", return_value=None):
            adb = ADBUtility()
            # Fallback to "adb" because /fake/sdk/platform-tools/adb doesn't exist
            assert adb._adb_path == "adb"

    def test_get_connected_devices_parses_output(self):
        """get_connected_devices should parse 'adb devices -l' output correctly."""
        from subprocess import CompletedProcess

        with patch.object(ADBUtility, "_run_cmd") as mock_run:
            mock_run.return_value = (0, (
                "List of devices attached\n"
                "emulator-5554          device product:sdk_gphone64_x86_64 model:Android_SDK_built_for_x86_64\n"
                "R58N51XXXXX            device usb:1-1 product:oneplus_udon model:CPH2717\n"
                "192.168.1.100:5555     device product:oneplus_udon model:CPH2717\n"
            ), "")

            adb = ADBUtility()
            devices = adb.get_connected_devices()

            assert len(devices) == 3
            assert devices[0]["udid"] == "emulator-5554"
            assert devices[1]["udid"] == "R58N51XXXXX"
            assert devices[2]["udid"] == "192.168.1.100:5555"

    def test_parse_aapt_output(self):
        """AAPT badging output should be parsed correctly."""
        aapt_output = (
            "package: name='com.swaglabsmobileapp' versionCode='3' versionName='3.2.1'\n"
            "sdkVersion:'30'\n"
            "targetSdkVersion:'34'\n"
        )
        adb = ADBUtility()
        result = adb._parse_aapt_output(aapt_output)

        assert result["packageName"] == "com.swaglabsmobileapp"
        assert result["versionCode"] == "3"
        assert result["versionName"] == "3.2.1"
