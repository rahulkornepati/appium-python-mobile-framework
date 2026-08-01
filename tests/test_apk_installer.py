"""
Unit tests for the Intelligent APK Installation Manager components.

Tests cover:
  - AppInstallationCache (thread-safe per-device cache)
  - APKVersionComparator (version comparison logic)
  - APKInstallationManager (orchestration — uses mocks for ADB)

These tests are **unit tests** and do NOT require a real device or ADB.
"""

import json
import os
import tempfile
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.apk_installer import (
    APKInstallationError,
    APKInstallationManager,
    APKVersionComparator,
    DeviceNotConnectedError,
)
from core.installation_cache import AppInstallationCache, InstallState


# =============================================================================
# AppInstallationCache Tests
# =============================================================================


class TestAppInstallationCache:
    """Tests for the thread-safe per-device installation cache."""

    def setup_method(self):
        # Use a fresh cache for each test (don't rely on singleton)
        self.cache = AppInstallationCache()
        self.cache.reset()

    def test_initial_state_is_not_checked(self):
        """A device that has never been checked should return NOT_CHECKED."""
        assert self.cache.get_state("emulator-5554") == InstallState.NOT_CHECKED
        assert self.cache.needs_installation("emulator-5554") is True
        assert self.cache.is_installed("emulator-5554") is False
        assert self.cache.is_failed("emulator-5554") is False

    def test_mark_installed(self):
        """After mark_installed, the cache should report installed."""
        self.cache.mark_installed("R58N51XXXXX")
        assert self.cache.get_state("R58N51XXXXX") == InstallState.INSTALLED
        assert self.cache.is_installed("R58N51XXXXX") is True
        assert self.cache.needs_installation("R58N51XXXXX") is False

    def test_mark_failed(self):
        """After mark_failed, the cache should report failed and need retry."""
        self.cache.mark_failed("R58N51XXXXX")
        assert self.cache.get_state("R58N51XXXXX") == InstallState.INSTALL_FAILED
        assert self.cache.is_failed("R58N51XXXXX") is True
        assert self.cache.needs_installation("R58N51XXXXX") is True

    def test_per_device_independence(self):
        """Two different devices must have independent state."""
        self.cache.mark_installed("device_a")
        self.cache.mark_failed("device_b")

        assert self.cache.is_installed("device_a") is True
        assert self.cache.is_failed("device_a") is False
        assert self.cache.is_installed("device_b") is False
        assert self.cache.is_failed("device_b") is True

    def test_version_info_caching(self):
        """Version info should be stored and retrievable per device."""
        version = {"versionName": "3.2.1", "versionCode": "3"}
        self.cache.set_version_info("R58N51XXXXX", version)
        retrieved = self.cache.get_version_info("R58N51XXXXX")
        assert retrieved == version

    def test_version_info_isolated_per_device(self):
        """Version info should be separate for each device."""
        self.cache.set_version_info("device_a", {"versionName": "1.0", "versionCode": "1"})
        self.cache.set_version_info("device_b", {"versionName": "2.0", "versionCode": "2"})
        assert self.cache.get_version_info("device_a") == {"versionName": "1.0", "versionCode": "1"}
        assert self.cache.get_version_info("device_b") == {"versionName": "2.0", "versionCode": "2"}

    def test_reset_clears_all_state(self):
        """reset() should clear both state and version info for all devices."""
        self.cache.mark_installed("device_a")
        self.cache.set_version_info("device_a", {"versionName": "1.0", "versionCode": "1"})
        self.cache.reset()

        assert self.cache.get_state("device_a") == InstallState.NOT_CHECKED
        assert self.cache.get_version_info("device_a") == {}

    def test_reset_device_clears_single_device(self):
        """reset_device() should clear only the specified device."""
        self.cache.mark_installed("device_a")
        self.cache.mark_installed("device_b")
        self.cache.reset_device("device_a")

        assert self.cache.is_installed("device_a") is False
        assert self.cache.is_installed("device_b") is True

    def test_thread_safety(self):
        """Concurrent access from multiple threads must not corrupt state."""
        errors = []

        def worker(device_id: str):
            try:
                for _ in range(100):
                    self.cache.mark_installed(device_id)
                    assert self.cache.is_installed(device_id) is True
                    self.cache.reset_device(device_id)
                    assert self.cache.is_installed(device_id) is False
            except Exception as e:
                errors.append(e)

        threads = [
            threading.Thread(target=worker, args=(f"device_{i}",))
            for i in range(10)
        ]

        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(errors) == 0, f"Thread safety errors: {errors}"

    def test_singleton_behavior(self):
        """get_instance() should return the same object."""
        # Reset singleton for test purity
        AppInstallationCache._instance = None
        cache1 = AppInstallationCache.get_instance()
        cache2 = AppInstallationCache.get_instance()
        assert cache1 is cache2


# =============================================================================
# APKVersionComparator Tests
# =============================================================================


class TestAPKVersionComparator:
    """Tests for the APK version comparison logic."""

    @pytest.mark.parametrize(
        "apk_info, installed_info, force_downgrade, expected",
        [
            # Same version → skip
            (
                {"versionName": "3.2.1", "versionCode": "3"},
                {"versionName": "3.2.1", "versionCode": "3"},
                False,
                "skip",
            ),
            # APK newer → install
            (
                {"versionName": "4.0.0", "versionCode": "4"},
                {"versionName": "3.2.1", "versionCode": "3"},
                False,
                "install",
            ),
            # Installed newer, no force downgrade → skip
            (
                {"versionName": "3.2.1", "versionCode": "3"},
                {"versionName": "4.0.0", "versionCode": "4"},
                False,
                "skip",
            ),
            # Installed newer, force downgrade → downgrade
            (
                {"versionName": "3.2.1", "versionCode": "3"},
                {"versionName": "4.0.0", "versionCode": "4"},
                True,
                "downgrade",
            ),
            # Not installed at all → install
            (
                {"versionName": "3.2.1", "versionCode": "3"},
                {},
                False,
                "install",
            ),
            # APK version code 0 → install to be safe
            (
                {"versionName": "3.2.1", "versionCode": "0"},
                {"versionName": "3.2.1", "versionCode": "3"},
                False,
                "install",
            ),
        ],
    )
    def test_version_comparison(
        self,
        apk_info: dict,
        installed_info: dict,
        force_downgrade: bool,
        expected: str,
    ):
        """Test various version comparison scenarios."""
        result = APKVersionComparator.needs_installation(
            apk_info, installed_info, force_downgrade
        )
        assert result == expected

    def test_large_version_codes(self):
        """Version codes can be large integers (e.g. 300000001)."""
        apk = {"versionName": "3.2.1", "versionCode": "300000002"}
        installed = {"versionName": "3.2.0", "versionCode": "300000001"}
        result = APKVersionComparator.needs_installation(apk, installed)
        assert result == "install"

    def test_version_code_parsing_invalid(self):
        """Invalid version codes should be handled gracefully."""
        apk = {"versionName": "1.0", "versionCode": "not_a_number"}
        installed = {"versionName": "1.0", "versionCode": "1"}
        result = APKVersionComparator.needs_installation(apk, installed)
        # When APK version code can't be parsed, it should install
        assert result == "install"

    def test_empty_installed_info(self):
        """Empty installed info means package is not installed → install."""
        apk = {"versionName": "1.0", "versionCode": "1"}
        result = APKVersionComparator.needs_installation(apk, {})
        assert result == "install"


# =============================================================================
# APKInstallationManager Tests (mocked)
# =============================================================================


class TestAPKInstallationManager:
    """Tests for the APKInstallationManager with mocked ADB and filesystem."""

    @pytest.fixture
    def temp_apk_path(self):
        """Create a temporary 'APK' file for testing."""
        with tempfile.NamedTemporaryFile(suffix=".apk", delete=False) as f:
            f.write(b"fake apk content")
            temp_path = f.name
        yield temp_path
        if os.path.exists(temp_path):
            os.unlink(temp_path)

    @pytest.fixture
    def manager(self):
        """Create an APKInstallationManager with mocked ADB."""
        manager = APKInstallationManager()
        # Use a fresh cache
        manager._cache = AppInstallationCache()
        manager._cache.reset()
        return manager

    @pytest.fixture
    def mock_adb(self, manager):
        """Replace the ADB utility with a mock."""
        mock = MagicMock()
        manager._adb = mock
        return mock

    def test_ensure_installed_skips_when_cached(self, manager, mock_adb, temp_apk_path):
        """If the cache says INSTALLED, ADB should not be called."""
        manager._cache.mark_installed("device_test")
        result = manager.ensure_app_installed(
            device_udid="device_test",
            apk_path=temp_apk_path,
            package_name="com.test.app",
        )
        assert result is True
        # ADB should not have been called at all
        mock_adb.is_device_online.assert_not_called()

    def test_ensure_installed_raises_when_device_offline(self, manager, mock_adb, temp_apk_path):
        """If the device is not online, a DeviceNotConnectedError should be raised."""
        mock_adb.is_device_online.return_value = False

        with pytest.raises(DeviceNotConnectedError):
            manager.ensure_app_installed(
                device_udid="offline_device",
                apk_path=temp_apk_path,
                package_name="com.test.app",
            )

    def test_ensure_installed_skips_when_version_matches(self, manager, mock_adb, temp_apk_path):
        """When installed version matches APK version, installation should be skipped."""
        # Device online
        mock_adb.is_device_online.return_value = True
        # APK version info
        mock_adb.get_apk_version_info.return_value = {
            "packageName": "com.test.app",
            "versionName": "3.2.1",
            "versionCode": "3",
        }
        # Installed version matches
        mock_adb.get_package_version_info.return_value = {
            "versionName": "3.2.1",
            "versionCode": "3",
        }

        result = manager.ensure_app_installed(
            device_udid="device_test",
            apk_path=temp_apk_path,
            package_name="com.test.app",
        )
        assert result is True
        # install_apk should NOT have been called
        mock_adb.install_apk.assert_not_called()
        # Cache should be set to INSTALLED
        assert manager._cache.is_installed("device_test") is True

    def test_ensure_installed_installs_when_newer_apk(self, manager, mock_adb, temp_apk_path):
        """When APK version is newer, installation should proceed."""
        mock_adb.is_device_online.return_value = True
        mock_adb.get_apk_version_info.return_value = {
            "packageName": "com.test.app",
            "versionName": "4.0.0",
            "versionCode": "4",
        }
        mock_adb.get_package_version_info.side_effect = [
            # First call: old version installed
            {"versionName": "3.2.1", "versionCode": "3"},
            # Second call (after install): new version
            {"versionName": "4.0.0", "versionCode": "4"},
        ]
        mock_adb.install_apk.return_value = True

        result = manager.ensure_app_installed(
            device_udid="device_test",
            apk_path=temp_apk_path,
            package_name="com.test.app",
        )
        assert result is True
        mock_adb.install_apk.assert_called_once()
        assert manager._cache.is_installed("device_test") is True

    def test_ensure_installed_installs_when_not_installed(self, manager, mock_adb, temp_apk_path):
        """When the package is not installed at all, installation should proceed."""
        mock_adb.is_device_online.return_value = True
        mock_adb.get_apk_version_info.return_value = {
            "packageName": "com.test.app",
            "versionName": "1.0.0",
            "versionCode": "1",
        }
        mock_adb.get_package_version_info.return_value = {}  # Not installed
        mock_adb.install_apk.return_value = True

        # After install, get_package_version_info returns the new version
        def side_effect(*args, **kwargs):
            if mock_adb.install_apk.called:
                return {"versionName": "1.0.0", "versionCode": "1"}
            return {}

        mock_adb.get_package_version_info.side_effect = side_effect

        result = manager.ensure_app_installed(
            device_udid="device_test",
            apk_path=temp_apk_path,
            package_name="com.test.app",
        )
        assert result is True
        mock_adb.install_apk.assert_called_once()
        assert manager._cache.is_installed("device_test") is True

    def test_ensure_installed_raises_on_failure(self, manager, mock_adb, temp_apk_path):
        """When installation fails, APKInstallationError should be raised."""
        mock_adb.is_device_online.return_value = True
        mock_adb.get_apk_version_info.return_value = {
            "packageName": "com.test.app",
            "versionName": "4.0.0",
            "versionCode": "4",
        }
        mock_adb.get_package_version_info.return_value = {
            "versionName": "3.2.1",
            "versionCode": "3",
        }
        mock_adb.install_apk.return_value = False  # Installation fails

        with pytest.raises(APKInstallationError):
            manager.ensure_app_installed(
                device_udid="device_test",
                apk_path=temp_apk_path,
                package_name="com.test.app",
            )
        assert manager._cache.is_failed("device_test") is True

    def test_force_recheck_resets_cache(self, manager):
        """force_recheck should reset the cache for a specific device."""
        manager._cache.mark_installed("device_test")
        assert manager._cache.is_installed("device_test") is True

        manager.force_recheck("device_test")
        assert manager._cache.is_installed("device_test") is False
        assert manager._cache.needs_installation("device_test") is True
