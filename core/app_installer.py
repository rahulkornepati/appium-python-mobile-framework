"""App Installer for managing mobile application installation.

Handles APK installation, uninstallation, and app lifecycle
operations for test execution.
"""

import os
import subprocess
from typing import Any, Optional

from utils.logger import get_logger


class AppInstaller:
    """Manages app installation and lifecycle operations."""

    def __init__(self, driver: Optional[Any] = None):
        self._driver = driver
        self._logger = get_logger(__name__)

    def install_app(self, apk_path: str, udid: str = "") -> bool:
        """Install an APK on a device.

        Args:
            apk_path: Path to the APK file.
            udid: Device UDID (optional, uses first device if empty).

        Returns:
            True if installation succeeded.
        """
        if not os.path.exists(apk_path):
            self._logger.error(f"APK not found: {apk_path}")
            return False

        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend(["install", "-r", "-d", apk_path])

            output = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=60)
            result = output.decode("utf-8").strip()

            if "Success" in result:
                self._logger.info(f"App installed successfully: {apk_path}")
                return True
            else:
                self._logger.error(f"App installation failed: {result}")
                return False

        except subprocess.CalledProcessError as e:
            self._logger.error(f"App installation command failed: {e.output.decode()}")
            return False
        except Exception as e:
            self._logger.error(f"Failed to install app: {e}")
            return False

    def uninstall_app(
        self, package_name: str = "com.swaglabsmobileapp", udid: str = ""
    ) -> bool:
        """Uninstall an app from a device.

        Args:
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if uninstallation succeeded.
        """
        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend(["uninstall", package_name])

            subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=30)
            self._logger.info(f"App uninstalled: {package_name}")
            return True

        except subprocess.CalledProcessError:
            self._logger.warning(f"App was not installed: {package_name}")
            return True
        except Exception as e:
            self._logger.error(f"Failed to uninstall app: {e}")
            return False

    def is_app_installed(
        self, package_name: str = "com.swaglabsmobileapp", udid: str = ""
    ) -> bool:
        """Check if an app is installed on a device.

        Args:
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if app is installed.
        """
        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend(["shell", "pm", "list", "packages", package_name])

            output = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
            return package_name in output.decode("utf-8")

        except Exception:
            return False

    def clear_app_data(
        self, package_name: str = "com.swaglabsmobileapp", udid: str = ""
    ) -> bool:
        """Clear app data for a fresh start.

        Args:
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if data cleared successfully.
        """
        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend(["shell", "pm", "clear", package_name])

            subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
            self._logger.info(f"App data cleared: {package_name}")
            return True

        except Exception as e:
            self._logger.error(f"Failed to clear app data: {e}")
            return False

    def install_via_appium(self, apk_path: str) -> bool:
        """Install the app using Appium driver.

        Args:
            apk_path: Path to the APK file.

        Returns:
            True if installation succeeded.
        """
        if not self._driver:
            self._logger.error("No driver available for Appium installation")
            return False

        try:
            self._logger.info(f"Installing app via Appium: {apk_path}")
            self._driver.install_app(apk_path)
            return True
        except Exception as e:
            self._logger.error(f"Appium installation failed: {e}")
            return False

    def reinstall_app(self, apk_path: str, package_name: str = "com.swaglabsmobileapp") -> bool:
        """Reinstall the app (uninstall then install).

        Args:
            apk_path: Path to the APK file.
            package_name: Android package name.

        Returns:
            True if reinstallation succeeded.
        """
        self.uninstall_app(package_name)
        return self.install_app(apk_path)
