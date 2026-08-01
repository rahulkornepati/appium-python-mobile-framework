"""Android desired capabilities configuration.

This module provides the desired capabilities for Android devices
following the Appium Desired Capabilities standard (W3C WebDriver Protocol).
"""

import os
from pathlib import Path
from typing import Dict, Any
from config.config_reader import ConfigReader


class AndroidCapabilities:
    """Factory for Android device desired capabilities."""

    def __init__(self, config: ConfigReader):
        self._config = config

    @staticmethod
    def _resolve_app_path(app_path: str) -> str:
        """Resolve relative app paths to absolute from the project root.

        Appium resolves relative paths from the server's working directory,
        which may differ from the project root. By converting to an absolute
        path, we ensure the APK is always found regardless of where Appium
        was started.
        """
        if os.path.isabs(app_path):
            return app_path
        # Resolve relative to the framework root (MobileAutomationFramework/)
        framework_root = Path(__file__).resolve().parent.parent.parent
        resolved = framework_root / app_path
        return str(resolved)

    def get_capabilities(self, device_udid: str = "") -> Dict[str, Any]:
        """Build and return Android desired capabilities."""
        caps: Dict[str, Any] = {
            # Platform settings
            "platformName": self._config.get("device.platform", "Android"),
            "appium:platformVersion": self._config.get("device.platform_version", "12.0"),
            "appium:deviceName": self._config.get("device.device_name", "emulator-5554"),
            "appium:automationName": self._config.get("device.automation_name", "UiAutomator2"),

            # App settings
            "appium:app": self._resolve_app_path(self._config.get("app.path", "apps/sauce-labs-demo.apk")),
            "appium:appPackage": self._config.get("app.package", "com.swaglabsmobileapp"),
            "appium:appActivity": self._config.get("app.activity", ".MainActivity"),

            # Session settings
            "appium:noReset": self._config.get("device.no_reset", False),
            "appium:fullReset": self._config.get("device.full_reset", True),
            "appium:newCommandTimeout": self._config.get("appium.command_timeout", 60),

            # Wait settings
            "appium:waitTimeout": self._config.get("appium.wait_timeout", 30),

            # ADB timeouts (increase for real devices with large APKs)
            "appium:androidInstallTimeout": 200000,
            "appium:adbExecTimeout": 120000,
            "appium:appPushTimeout": 120000,

            # Other settings
            "appium:autoGrantPermissions": True,
            "appium:disableIdLocatorAutocompletion": True,
            "appium:disableWindowAnimation": True,
            "appium:ignoreHiddenApiPolicyError": True,
            "appium:ensureWebviewsHavePages": True,
        }

        # Override with specific device UDID if provided
        if device_udid:
            caps["appium:udid"] = device_udid
            caps["appium:deviceName"] = device_udid
        else:
            configured_udid = self._config.get("device.udid", "")
            if configured_udid:
                caps["appium:udid"] = configured_udid

        return caps
