"""Capability Manager for building and managing desired capabilities.

Provides a centralized manager for constructing platform-specific
desired capabilities with support for multiple devices and environments.
"""

from typing import Any, Dict, List, Optional

from config.capabilities import AndroidCapabilities
from config.config_reader import ConfigReader
from utils.logger import get_logger
from utils.yaml_reader import YamlReader


class CapabilityManager:
    """Manages desired capabilities for multiple devices and platforms."""

    def __init__(self, config: Optional[ConfigReader] = None):
        self._config = config or ConfigReader()
        self._yaml_reader = YamlReader()
        self._logger = get_logger(__name__)

    def get_android_capabilities(
        self, device_udid: str = ""
    ) -> Dict[str, Any]:
        """Get Android capabilities.

        Args:
            device_udid: Optional specific device UDID.

        Returns:
            Android desired capabilities dict.
        """
        android_caps = AndroidCapabilities(self._config)
        return android_caps.get_capabilities(device_udid)

    def get_capabilities_for_device(
        self, device_config: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build capabilities from a device configuration dict.

        Args:
            device_config: Device configuration from devices.yaml.

        Returns:
            Desired capabilities for the specified device.
        """
        caps: Dict[str, Any] = {
            "platformName": device_config.get("platform", "Android"),
            "appium:platformVersion": device_config.get("platform_version", "12.0"),
            "appium:deviceName": device_config.get("device_name", "emulator-5554"),
            "appium:udid": device_config.get("udid", ""),
            "appium:automationName": device_config.get("automation_name", "UiAutomator2"),
            "appium:app": self._config.get("app.path", "apps/sauce-labs-demo.apk"),
            "appium:appPackage": self._config.get("app.package", "com.swaglabsmobileapp"),
            "appium:appActivity": self._config.get("app.activity", ".MainActivity"),
            "appium:noReset": self._config.get("device.no_reset", False),
            "appium:fullReset": self._config.get("device.full_reset", True),
            "appium:newCommandTimeout": self._config.get("appium.command_timeout", 60),
            "appium:autoGrantPermissions": True,
        }
        return caps

    def get_all_device_capabilities(self) -> List[Dict[str, Any]]:
        """Get capabilities for all configured devices.

        Returns:
            List of capability dicts for all devices.
        """
        devices = self._yaml_reader.get_devices()
        capabilities = []
        for device in devices:
            try:
                caps = self.get_capabilities_for_device(device)
                capabilities.append(caps)
            except Exception as e:
                self._logger.warning(
                    f"Failed to build capabilities for device "
                    f"{device.get('name', 'unknown')}: {e}"
                )
        return capabilities

    def merge_capabilities(
        self, base_caps: Dict[str, Any], override_caps: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Merge override capabilities into base capabilities.

        Args:
            base_caps: Base capabilities dict.
            override_caps: Override capabilities dict.

        Returns:
            Merged capabilities dict.
        """
        merged = dict(base_caps)
        merged.update(override_caps)
        return merged

    def validate_capabilities(self, caps: Dict[str, Any]) -> List[str]:
        """Validate required capabilities are present.

        Args:
            caps: Capabilities dict to validate.

        Returns:
            List of missing required capability names.
        """
        required = [
            "platformName",
            "appium:platformVersion",
            "appium:deviceName",
            "appium:automationName",
            "appium:appPackage",
            "appium:appActivity",
        ]
        missing = []
        for req in required:
            if req not in caps or not caps[req]:
                missing.append(req)
        return missing
