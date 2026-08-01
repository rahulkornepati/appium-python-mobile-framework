"""Device Helper for common device operations.

Provides utility methods for device interactions that combine
multiple lower-level operations.
"""

from typing import Any, Dict, Optional

from core.device_manager import DeviceManager
from core.app_installer import AppInstaller
from core.permission_handler import PermissionHandler
from utils.logger import get_logger


class DeviceHelper:
    """Unified helper for common device operations."""

    def __init__(self, driver: Optional[Any] = None):
        self._driver = driver
        self._device_manager = DeviceManager()
        self._app_installer = AppInstaller(driver)
        self._permission_handler = PermissionHandler(driver)
        self._logger = get_logger(__name__)

    def prepare_device_for_testing(
        self,
        apk_path: str = "apps/sauce-labs-demo.apk",
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> bool:
        """Prepare a device for testing: install app, grant permissions.

        Args:
            apk_path: Path to the APK file.
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if device is ready for testing.
        """
        self._logger.info("Preparing device for testing...")

        # Reinstall app for clean state
        self._app_installer.uninstall_app(package_name, udid)
        if not self._app_installer.install_app(apk_path, udid):
            self._logger.error("Failed to install app")
            return False

        # Grant all permissions
        self._permission_handler.grant_all_permissions(package_name, udid)

        self._logger.info("Device is ready for testing")
        return True

    def get_device_info(self, udid: str) -> Dict[str, str]:
        """Get detailed device information.

        Args:
            udid: Device UDID.

        Returns:
            Dict with device information.
        """
        return {
            "udid": udid,
            "model": self._device_manager.get_device_model(udid),
            "os_version": self._device_manager.get_device_os_version(udid),
            "available": str(self._device_manager.is_device_available(udid)),
        }

    def cleanup_after_test(
        self,
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> None:
        """Clean up after test execution.

        Args:
            package_name: Android package name.
            udid: Device UDID.
        """
        self._app_installer.clear_app_data(package_name, udid)
        self._logger.info("Device cleanup completed")
