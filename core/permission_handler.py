"""Permission Handler for managing mobile application permissions.

Handles granting, denying, and resetting app permissions
during test execution to ensure consistent behavior.
"""

import subprocess
from typing import Any, Dict, List, Optional

from utils.logger import get_logger


class PermissionHandler:
    """Manages app permissions during test execution."""

    # Common Android permissions
    PERMISSIONS = {
        "location": "android.permission.ACCESS_FINE_LOCATION",
        "camera": "android.permission.CAMERA",
        "storage": "android.permission.READ_EXTERNAL_STORAGE",
        "contacts": "android.permission.READ_CONTACTS",
        "sms": "android.permission.READ_SMS",
        "phone": "android.permission.READ_PHONE_STATE",
        "notifications": "android.permission.POST_NOTIFICATIONS",
    }

    def __init__(self, driver: Optional[Any] = None):
        self._driver = driver
        self._logger = get_logger(__name__)

    def grant_permission(
        self,
        permission: str,
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> bool:
        """Grant a specific permission to the app.

        Args:
            permission: The permission string or key from PERMISSIONS dict.
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if permission was granted.
        """
        permission_value = self.PERMISSIONS.get(permission, permission)

        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend([
                "shell", "pm", "grant", package_name, permission_value,
            ])

            subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
            self._logger.info(f"Granted permission: {permission_value}")
            return True

        except subprocess.CalledProcessError as e:
            self._logger.warning(
                f"Failed to grant permission '{permission_value}': {e.output.decode()}"
            )
            return False
        except Exception as e:
            self._logger.error(f"Error granting permission: {e}")
            return False

    def revoke_permission(
        self,
        permission: str,
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> bool:
        """Revoke a specific permission from the app.

        Args:
            permission: The permission string or key from PERMISSIONS dict.
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if permission was revoked.
        """
        permission_value = self.PERMISSIONS.get(permission, permission)

        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend([
                "shell", "pm", "revoke", package_name, permission_value,
            ])

            subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
            self._logger.info(f"Revoked permission: {permission_value}")
            return True

        except Exception as e:
            self._logger.error(f"Error revoking permission: {e}")
            return False

    def grant_all_permissions(
        self,
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> Dict[str, bool]:
        """Grant all common permissions to the app.

        Args:
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            Dict mapping permission names to success status.
        """
        results = {}
        for permission in self.PERMISSIONS:
            results[permission] = self.grant_permission(permission, package_name, udid)

        return results

    def reset_permissions(
        self,
        package_name: str = "com.swaglabsmobileapp",
        udid: str = "",
    ) -> bool:
        """Reset all permissions for the app.

        Args:
            package_name: Android package name.
            udid: Device UDID.

        Returns:
            True if permissions were reset.
        """
        try:
            cmd = ["adb"]
            if udid:
                cmd.extend(["-s", udid])
            cmd.extend([
                "shell", "pm", "reset-permissions", package_name,
            ])

            subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=10)
            self._logger.info(f"Permissions reset for: {package_name}")
            return True

        except Exception as e:
            self._logger.error(f"Error resetting permissions: {e}")
            return False

    def handle_permission_dialog(self, accept: bool = True) -> None:
        """Handle runtime permission dialog if present.

        Args:
            accept: True to accept (allow), False to deny.
        """
        if not self._driver:
            return

        try:
            from appium.webdriver.common.appiumby import AppiumBy

            button_text = "Allow" if accept else "Deny" if accept else "Deny"
            locator = (AppiumBy.ID, f"com.android.permissioncontroller:id/permission_{'allow' if accept else 'deny'}_button")

            # Alternative locator
            alt_locator = (AppiumBy.XPATH, f"//android.widget.Button[@text='{button_text}']")

            try:
                self._driver.find_element(*locator).click()
                self._logger.info(f"Permission dialog handled: {button_text}")
            except Exception:
                try:
                    self._driver.find_element(*alt_locator).click()
                    self._logger.info(f"Permission dialog handled via XPATH: {button_text}")
                except Exception:
                    self._logger.debug("No permission dialog present")

        except Exception as e:
            self._logger.debug(f"Error handling permission dialog: {e}")
