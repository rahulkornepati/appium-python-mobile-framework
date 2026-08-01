"""
EnvironmentValidator — Pre-execution environment validation.

Validates before the test suite starts:
  - Node.js, npm, Appium
  - Android SDK (ANDROID_HOME, platform-tools, build-tools)
  - Java (JAVA_HOME)
  - ADB connectivity
  - Connected devices
  - APK file existence
  - Required Python packages

Generates a formatted validation report.
"""

import importlib
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from utils.logger import get_logger


class ValidationError(Exception):
    """Raised when an environment validation check fails."""


class EnvironmentValidator:
    """Validates the complete environment before test execution.

    Usage::

        validator = EnvironmentValidator()
        is_valid, errors, warnings = validator.validate_all()
        if not is_valid:
            print(validator.format_report())
            sys.exit(1)
    """

    def __init__(self, config: Optional[Any] = None):
        self._config = config
        self._logger = get_logger(__name__)
        self._results: List[Dict[str, str]] = []
        self._errors: List[str] = []
        self._warnings: List[str] = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate_all(self) -> Tuple[bool, List[str], List[str]]:
        """Run all validation checks.

        Returns:
            Tuple of (is_valid, errors, warnings).
        """
        self._results.clear()
        self._errors.clear()
        self._warnings.clear()

        checks = [
            ("Python Version", self._check_python_version),
            ("Node.js", self._check_command, "node", ["--version"]),
            ("npm", self._check_command, "npm", ["--version"]),
            ("Appium", self._check_command, "npx", ["appium", "--version"]),
            ("Appium Drivers", self._check_appium_drivers),
            ("Java (JAVA_HOME)", self._check_java_home),
            ("Android SDK (ANDROID_HOME)", self._check_android_home),
            ("ADB", self._check_command, "adb", ["version"]),
            ("Connected Devices", self._check_connected_devices),
            ("APK File", self._check_apk_file),
            ("Python Packages", self._check_python_packages),
            ("Required Directories", self._check_directories),
        ]

        for check in checks:
            name = check[0]
            method = check[1]
            args = check[2:]
            try:
                method(*args)
                self._add_result(name, "PASS", "")
            except ValidationError as e:
                self._add_result(name, "FAIL", str(e))
                self._errors.append(f"{name}: {e}")
            except Exception as e:
                self._add_result(name, "ERROR", str(e))
                self._errors.append(f"{name}: {e}")

        return len(self._errors) == 0, self._errors, self._warnings

    def format_report(self) -> str:
        """Generate a formatted validation report string."""
        lines = []
        lines.append("=" * 70)
        lines.append("ENVIRONMENT VALIDATION REPORT")
        lines.append("=" * 70)

        for result in self._results:
            status_icon = "✅" if result["status"] == "PASS" else "❌"
            lines.append(
                f"  {status_icon} {result['check']}: {result['status']}"
            )
            if result["detail"]:
                lines.append(f"     {result['detail']}")

        if self._warnings:
            lines.append("")
            lines.append("⚠️  WARNINGS:")
            for w in self._warnings:
                lines.append(f"  - {w}")

        if self._errors:
            lines.append("")
            lines.append("❌ ERRORS (must fix):")
            for e in self._errors:
                lines.append(f"  - {e}")

        lines.append("=" * 70)
        return "\n".join(lines)

    def is_ready(self) -> bool:
        """Quick check if the environment is ready.

        Returns:
            True if no critical validation errors exist.
        """
        return len(self._errors) == 0

    # ------------------------------------------------------------------
    # Individual checks
    # ------------------------------------------------------------------

    def _check_python_version(self) -> None:
        """Check Python version is 3.11+."""
        version = sys.version_info
        if version.major < 3 or (version.major == 3 and version.minor < 11):
            raise ValidationError(
                f"Python 3.11+ required, found {version.major}.{version.minor}"
            )

    def _check_command(self, cmd: str, arg: str) -> None:
        """Check if a command-line tool is available.

        Raises:
            ValidationError: If the command is not found or fails.
        """
        try:
            result = subprocess.run(
                [cmd, arg],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if result.returncode != 0:
                raise ValidationError(
                    f"Command '{cmd} {arg}' failed: {result.stderr.strip()}"
                )
        except FileNotFoundError:
            raise ValidationError(
                f"'{cmd}' not found on PATH. Please install it."
            )
        except subprocess.TimeoutExpired:
            raise ValidationError(f"'{cmd} {arg}' timed out")

    def _check_java_home(self) -> None:
        """Check JAVA_HOME is set and points to a valid JDK."""
        try:
            from core.environment_manager import EnvironmentManager
            java_home = EnvironmentManager.get_java_home()
        except (ImportError, RuntimeError) as e:
            raise ValidationError(f"JAVA_HOME validation failed: {e}")

    def _check_android_home(self) -> None:
        """Check ANDROID_HOME is set and contains expected directories."""
        try:
            from core.environment_manager import EnvironmentManager
            sdk = EnvironmentManager.get_android_sdk()
            # Check for essential SDK components
            missing = []
            for required_dir in ["platform-tools", "build-tools", "platforms"]:
                if not Path(sdk, required_dir).exists():
                    missing.append(required_dir)
            if missing:
                raise ValidationError(
                    f"Android SDK missing required components: {', '.join(missing)}"
                )
        except RuntimeError as e:
            raise ValidationError(str(e))

    def _check_appium_drivers(self) -> None:
        """Check that required Appium drivers are installed."""
        try:
            result = subprocess.run(
                ["npx", "appium", "driver", "list", "--installed"],
                capture_output=True,
                text=True,
                timeout=30,
            )
            output = result.stdout + result.stderr
            if "uiautomator2" not in output.lower():
                raise ValidationError(
                    "UiAutomator2 driver not installed. Run: npx appium driver install uiautomator2"
                )
        except FileNotFoundError:
            raise ValidationError("npx not found")

    def _check_connected_devices(self) -> None:
        """Check that at least one Android device is connected."""
        try:
            result = subprocess.run(
                ["adb", "devices", "-l"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            lines = [l for l in result.stdout.splitlines() if l.strip() and "device" in l and "attached" not in l]
            if not lines:
                self._warnings.append("No Android devices connected via ADB")
            else:
                # Show connected devices
                devices = []
                for line in lines:
                    parts = line.split()
                    if len(parts) >= 2 and parts[1] == "device":
                        udid = parts[0]
                        model = ""
                        for p in parts[2:]:
                            if p.startswith("model:"):
                                model = p.split(":")[1]
                        devices.append(f"{udid} ({model})")
                if devices:
                    self._logger.info(f"Connected devices: {', '.join(devices)}")
        except FileNotFoundError:
            raise ValidationError("adb not found on PATH")

    def _check_apk_file(self) -> None:
        """Check that the APK file exists at the configured path."""
        from config.config_reader import ConfigReader

        config = self._config or ConfigReader()
        apk_path = config.get("app.path", "apps/sauce-labs-demo.apk")

        # Resolve relative path
        if not os.path.isabs(apk_path):
            apk_path = os.path.join(os.getcwd(), apk_path)

        if not os.path.isfile(apk_path):
            raise ValidationError(f"APK file not found: {apk_path}")

        size_kb = os.path.getsize(apk_path) / 1024
        if size_kb < 100:
            self._warnings.append(
                f"APK file is very small ({size_kb:.0f} KB): {apk_path}"
            )

    def _check_python_packages(self) -> None:
        """Check that all required Python packages are installed."""
        required = [
            "appium",
            "pytest",
            "selenium",
            "yaml",
            "openpyxl",
        ]
        missing = []
        for package in required:
            try:
                importlib.import_module(package)
            except ImportError:
                missing.append(package)

        if missing:
            self._warnings.append(
                f"Missing Python packages: {', '.join(missing)}. "
                "Run: pip install -r requirements.txt"
            )

    def _check_directories(self) -> None:
        """Check that required directories exist."""
        required_dirs = [
            "apps",
            "config",
            "config/environment",
            "config/capabilities",
            "config/capabilities/devices",
            "logs",
            "reports",
            "resources",
        ]
        missing = []
        for d in required_dirs:
            if not Path(d).is_dir():
                missing.append(d)
        if missing:
            self._warnings.append(f"Missing directories: {', '.join(missing)}")

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _add_result(self, check: str, status: str, detail: str) -> None:
        """Add a validation result."""
        self._results.append({
            "check": check,
            "status": status,
            "detail": detail,
        })
