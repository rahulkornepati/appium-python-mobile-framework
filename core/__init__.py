"""
Core Framework Components.

This module exports all major framework components following the
clean architecture pattern. Each component has a single responsibility
and is injectable for testability.
"""


class FrameworkError(Exception):
    """Base exception for all framework-level errors.

    All custom exceptions in the framework should inherit from this class
    so that top-level handlers can distinguish framework errors from
    unexpected Python/runtime errors.

    Usage::

        try:
            ...
        except FrameworkError:
            # Known framework error — handle gracefully
        except Exception:
            # Unexpected error — log and re-raise
    """


class FrameworkConfigurationError(FrameworkError):
    """Raised when the framework is misconfigured."""


class FrameworkDeviceError(FrameworkError):
    """Raised for device-related issues (offline, unauthorized, missing)."""


class FrameworkDriverError(FrameworkError):
    """Raised for driver creation or session issues."""


class FrameworkAppInstallError(FrameworkError):
    """Raised when APK installation or verification fails."""


class FrameworkLocatorError(FrameworkError):
    """Raised when an element cannot be located by any strategy."""

from .driver_factory import DriverFactory
from .driver_manager import DriverManager
from .base_page import BasePage
from .base_test import BaseTest
from .capability_manager import CapabilityManager
from .device_manager import DeviceManager
from .report_manager import ReportManager
from .app_installer import AppInstaller
from .permission_handler import PermissionHandler

# Intelligent APK Installation Manager
from .apk_installer import (
    APKInstallationManager,
    APKVersionComparator,
    APKInstallationError,
    APKVersionError,
)
from .installation_cache import AppInstallationCache, InstallState

# Automatic Device Capability Discovery
from .adb_utility import ADBUtility, ADBError, ADBDeviceOfflineError, ADBTimeoutError
from .capability_cache import CapabilityCache
from .device_discovery_service import DeviceDiscoveryService, DeviceCapabilityManager

# Appium Server Manager
from .appium_server_manager import (
    AppiumServerManager,
    AppiumServerError,
    PortInUseError,
    ServerTimeoutError,
)

# Locator Manager
from .locator_manager import LocatorManager, LocatorRepair, LocatorStrategy

# Screenshot Manager
from .screenshot_manager import ScreenshotManager

# Environment Validator
from .environment_validator import EnvironmentValidator, ValidationError

# Test State Manager
from .state_manager import TestStateManager

# Environment Manager (never sets env vars, only reads them)
from .environment_manager import EnvironmentManager

__all__ = [
    # Core
    "DriverFactory",
    "DriverManager",
    "BasePage",
    "BaseTest",
    "CapabilityManager",
    "DeviceManager",
    "ReportManager",
    "AppInstaller",
    "PermissionHandler",
    # APK Installation Manager
    "APKInstallationManager",
    "APKVersionComparator",
    "APKInstallationError",
    "APKVersionError",
    "AppInstallationCache",
    "InstallState",
    # Device Capability Discovery
    "ADBUtility",
    "ADBError",
    "ADBDeviceOfflineError",
    "ADBTimeoutError",
    "CapabilityCache",
    "DeviceDiscoveryService",
    "DeviceCapabilityManager",
    # Appium Server Manager
    "AppiumServerManager",
    "AppiumServerError",
    "PortInUseError",
    "ServerTimeoutError",
    # Locator Manager
    "LocatorManager",
    "LocatorRepair",
    "LocatorStrategy",
    # Screenshot Manager
    "ScreenshotManager",
    # Environment Validator
    "EnvironmentValidator",
    "ValidationError",
    # Test State Manager
    "TestStateManager",
    # Environment Manager
    "EnvironmentManager",
]
