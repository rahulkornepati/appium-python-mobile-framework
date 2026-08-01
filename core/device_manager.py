"""Device Manager for managing mobile devices and emulators.

Provides functionality for device discovery, connection management,
and device lifecycle operations. Delegates low-level ADB commands
to the centralised ``ADBUtility`` to avoid code duplication.
"""

import subprocess
import time
from typing import Any, Dict, List, Optional

from config.config_reader import ConfigReader
from core.adb_utility import ADBUtility
from utils.logger import get_logger
from utils.yaml_reader import YamlReader


class DeviceManager:
    """Manages mobile devices and emulators for test execution.

    Uses ``ADBUtility`` for all low-level ADB operations instead of
    duplicating ADB command logic.
    """

    def __init__(self, config: Optional[ConfigReader] = None):
        self._yaml_reader = YamlReader()
        self._config = config or ConfigReader()
        self._adb = ADBUtility(self._config)
        self._logger = get_logger(__name__)

    def get_connected_devices(self) -> List[Dict[str, str]]:
        """Get a list of connected Android devices via ADB.

        Delegates to ``ADBUtility.get_connected_devices()``.

        Returns:
            List of dicts with device information.
        """
        return self._adb.get_connected_devices()

    def get_device_os_version(self, udid: str) -> str:
        """Get the Android OS version of a device.

        Args:
            udid: Device UDID.

        Returns:
            OS version string.
        """
        return self._adb.get_android_version(udid)

    def is_device_available(self, udid: str) -> bool:
        """Check if a specific device is available.

        Args:
            udid: Device UDID to check.

        Returns:
            True if device is connected and available.
        """
        return self._adb.is_device_online(udid)

    def wait_for_device(
        self, udid: str, timeout: int = 30
    ) -> bool:
        """Wait for a device to become available.

        Uses ``ADBUtility.wait_for_device()`` which does NOT use
        ``time.sleep()`` — it uses a polling loop with proper
        ``WebDriverWait``-style semantics.

        Args:
            udid: Device UDID.
            timeout: Maximum time to wait in seconds.

        Returns:
            True if device became available, False otherwise.
        """
        return self._adb.wait_for_device(udid, timeout)

    def get_device_model(self, udid: str) -> str:
        """Get the model name of a device.

        Args:
            udid: Device UDID.

        Returns:
            Device model name.
        """
        return self._adb.get_device_model(udid)

    def get_configured_devices(self) -> List[Dict[str, Any]]:
        """Get device configurations from the YAML file.

        Returns:
            List of device configuration dicts.
        """
        return self._yaml_reader.get_devices()

    def get_available_udids(self) -> List[str]:
        """Get list of all available device UDIDs.

        Returns:
            List of UDID strings.
        """
        return [d["udid"] for d in self.get_connected_devices()]

    def boot_emulator(
        self, avd_name: str = "Pixel_6_API_31", timeout: int = 120
    ) -> bool:
        """Boot an Android emulator.

        Args:
            avd_name: Name of the AVD to boot.
            timeout: Maximum time to wait for emulator to boot.

        Returns:
            True if emulator booted successfully.
        """
        self._logger.info(f"Booting emulator: {avd_name}")

        try:
            subprocess.Popen(
                ["emulator", "-avd", avd_name, "-no-snapshot", "-no-boot-anim"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )

            # Wait for device to appear (uses adb wait-for-device semantics)
            start = time.time()
            while time.time() - start < timeout:
                devices = self.get_connected_devices()
                if any(d["udid"].startswith("emulator") for d in devices):
                    boot_complete = self._adb.get_device_property(
                        next(d["udid"] for d in devices if d["udid"].startswith("emulator")),
                        "sys.boot_completed"
                    )
                    if boot_complete == "1":
                        self._logger.info(f"Emulator {avd_name} booted successfully")
                        return True
                time.sleep(5)

            self._logger.error(f"Emulator {avd_name} failed to boot within {timeout}s")
            return False

        except Exception as e:
            self._logger.error(f"Failed to boot emulator {avd_name}: {e}")
            return False
