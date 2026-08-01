"""Environment Manager — Single source of truth for environment variable resolution.

This module provides a **read-only** interface to all environment variables
used by the framework.  It **never** sets or overrides environment variables;
it only reads them from the system and validates that the referenced paths
actually exist.

Typical usage::

    from core.environment_manager import EnvironmentManager

    sdk = EnvironmentManager.get_android_sdk()
    java = EnvironmentManager.get_java_home()
    adb = EnvironmentManager.get_adb_path()

Design principles:
  - All methods are ``@staticmethod`` — no instance state, thread-safe by design.
  - Every method that returns a path validates that the path exists before
    returning it, raising ``RuntimeError`` with a descriptive message otherwise.
  - Embedded quote characters in environment variable values are automatically
    stripped to avoid the ``'"D:\\path\\" does not exist'`` class of error.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Optional

from utils.logger import get_logger

_logger = get_logger(__name__)


class EnvironmentManager:
    """Read-only accessor for all framework environment variables.

    All methods are **static** and **thread-safe**.
    """

    # ------------------------------------------------------------------
    # Android SDK
    # ------------------------------------------------------------------

    @staticmethod
    def get_android_sdk() -> str:
        """Resolve the Android SDK root directory.

        Priority (highest first):
          1. ``ANDROID_SDK_ROOT``
          2. ``ANDROID_HOME``

        Returns:
            Absolute path to the Android SDK root directory.

        Raises:
            RuntimeError: If neither variable is set or the path does not exist.
        """
        sdk = (
            os.environ.get("ANDROID_SDK_ROOT")
            or os.environ.get("ANDROID_HOME")
            or ""
        ).strip(' "\'')

        if not sdk:
            raise RuntimeError(
                "ANDROID_SDK_ROOT or ANDROID_HOME is not configured.\n"
                "Set one of these environment variables to your Android SDK root.\n"
                "Example: set ANDROID_SDK_ROOT=C:\\Users\\username\\AppData\\Local\\Android\\Sdk"
            )

        if not os.path.isdir(sdk):
            raise RuntimeError(
                f"Android SDK path does not exist: {sdk}\n"
                "Verify that ANDROID_SDK_ROOT or ANDROID_HOME points to a valid SDK."
            )

        _logger.debug("Android SDK: %s", sdk)
        return sdk

    @staticmethod
    def get_platform_tools() -> str:
        """Resolve the ``platform-tools`` directory.

        Returns:
            Absolute path to ``<SDK>/platform-tools``.

        Raises:
            RuntimeError: If SDK is not configured or platform-tools is missing.
        """
        sdk = EnvironmentManager.get_android_sdk()
        pt = os.path.join(sdk, "platform-tools")
        if not os.path.isdir(pt):
            raise RuntimeError(
                f"platform-tools directory not found at: {pt}\n"
                "Install Android SDK Platform Tools via SDK Manager."
            )
        return pt

    @staticmethod
    def get_adb_path() -> str:
        """Resolve the ``adb`` (or ``adb.exe``) executable path.

        Search order:
          1. ``<SDK>/platform-tools/adb.exe``
          2. ``<SDK>/platform-tools/adb``
          3. System ``PATH`` (via ``shutil.which``)

        Returns:
            Absolute path to the adb executable.

        Raises:
            RuntimeError: If adb cannot be found anywhere.
        """
        try:
            pt = EnvironmentManager.get_platform_tools()
            for exe in ("adb.exe", "adb"):
                candidate = os.path.join(pt, exe)
                if os.path.isfile(candidate):
                    return candidate
        except RuntimeError:
            pass  # Fall through to PATH check

        # Fallback: search PATH
        on_path = shutil.which("adb")
        if on_path:
            return on_path

        raise RuntimeError(
            "adb executable not found.\n"
            "Ensure Android SDK Platform Tools are installed and either\n"
            "ANDROID_SDK_ROOT / ANDROID_HOME is set, or adb is on PATH."
        )

    @staticmethod
    def get_emulator_path() -> str:
        """Resolve the ``emulator`` directory.

        Returns:
            Absolute path to ``<SDK>/emulator``.

        Raises:
            RuntimeError: If SDK is not configured or emulator directory missing.
        """
        sdk = EnvironmentManager.get_android_sdk()
        emu = os.path.join(sdk, "emulator")
        if not os.path.isdir(emu):
            raise RuntimeError(
                f"emulator directory not found at: {emu}\n"
                "Install Android Emulator via SDK Manager."
            )
        return emu

    @staticmethod
    def get_build_tools() -> str:
        """Resolve the ``build-tools`` directory, selecting the latest version.

        Returns:
            Absolute path to the newest ``<SDK>/build-tools/<version>``.

        Raises:
            RuntimeError: If SDK is not configured or no build-tools found.
        """
        sdk = EnvironmentManager.get_android_sdk()
        bt_root = os.path.join(sdk, "build-tools")
        if not os.path.isdir(bt_root):
            raise RuntimeError(
                f"build-tools directory not found at: {bt_root}\n"
                "Install Android SDK Build Tools via SDK Manager."
            )

        versions = sorted(
            (v for v in os.listdir(bt_root) if v[0].isdigit()),
            reverse=True,
        )
        if not versions:
            raise RuntimeError(
                f"No build-tools version directories found in: {bt_root}"
            )

        return os.path.join(bt_root, versions[0])

    @staticmethod
    def get_aapt_path() -> Optional[str]:
        """Resolve the ``aapt`` (or ``aapt.exe``) executable path.

        Searches the latest build-tools version for aapt.

        Returns:
            Absolute path to aapt, or ``None`` if not found.
        """
        try:
            bt = EnvironmentManager.get_build_tools()
            for exe in ("aapt.exe", "aapt"):
                candidate = os.path.join(bt, exe)
                if os.path.isfile(candidate):
                    return candidate
        except RuntimeError:
            pass
        return None

    # ------------------------------------------------------------------
    # Java
    # ------------------------------------------------------------------

    @staticmethod
    def get_java_home() -> str:
        """Resolve the Java JDK installation directory.

        Returns:
            Absolute path to the JDK root (parent of ``bin/java.exe``).

        Raises:
            RuntimeError: If ``JAVA_HOME`` is not set or the path does not exist.
        """
        java_home = (os.environ.get("JAVA_HOME") or "").strip(' "\'')

        if not java_home:
            raise RuntimeError(
                "JAVA_HOME environment variable is not configured.\n"
                "Set JAVA_HOME to your JDK installation directory.\n"
                "Example: set JAVA_HOME=C:\\Program Files\\Eclipse Adoptium\\jdk-17.0.14.7-hotspot"
            )

        if not os.path.isdir(java_home):
            raise RuntimeError(
                f"JAVA_HOME path does not exist: {java_home}\n"
                "Verify that JAVA_HOME points to a valid JDK directory."
            )

        # Verify java executable exists
        java_exe = "java.exe" if os.name == "nt" else "java"
        bin_path = os.path.join(java_home, "bin", java_exe)
        if not os.path.isfile(bin_path):
            found_on_path = shutil.which("java")
            if not found_on_path:
                raise RuntimeError(
                    f"java executable not found at {bin_path} or on PATH."
                )

        _logger.debug("JAVA_HOME: %s", java_home)
        return java_home

    # ------------------------------------------------------------------
    # Node.js / npm / Appium
    # ------------------------------------------------------------------

    @staticmethod
    def get_node_path() -> Optional[str]:
        """Resolve the ``node`` executable path.

        ``shutil.which`` on Windows automatically checks ``PATHEXT``
        extensions (``.exe``, ``.cmd``, etc.), so passing ``"node"`` is
        sufficient to find ``node.exe``.

        Returns:
            Absolute path to the node executable, or ``None`` if not on PATH.
        """
        node = shutil.which("node")
        if node:
            _logger.debug("Node.js: %s", node)
        return node

    @staticmethod
    def get_npm_path() -> Optional[str]:
        """Resolve the ``npm`` executable path.

        ``shutil.which`` on Windows automatically checks ``PATHEXT``
        extensions (``.exe``, ``.cmd``, etc.), so passing ``"npm"`` is
        sufficient to find ``npm.cmd``.

        Returns:
            Absolute path to npm, or ``None`` if not on PATH.
        """
        npm = shutil.which("npm")
        if npm:
            _logger.debug("npm: %s", npm)
        return npm

    @staticmethod
    def get_appium_path() -> Optional[str]:
        """Resolve Appium via ``npx appium`` or ``appium``.

        First tries ``npx appium`` (Appium 2.x), then ``appium`` directly.

        Returns:
            Command string (e.g., ``"npx appium"`` or ``"appium"``),
            or ``None`` if neither is available.
        """
        npx = shutil.which("npx")
        if npx:
            try:
                import subprocess
                result = subprocess.run(
                    [npx, "appium", "--version"],
                    capture_output=True, text=True, timeout=15,
                )
                if result.returncode == 0:
                    return f"{npx} appium"
            except Exception:
                pass

        # Fallback: try appium directly
        appium = shutil.which("appium")
        if appium:
            return appium

        return None

    # ------------------------------------------------------------------
    # Environment validation
    # ------------------------------------------------------------------

    @staticmethod
    def validate_all(raise_on_error: bool = True) -> dict[str, bool]:
        """Validate all required environment variables and paths.

        Args:
            raise_on_error: If True, raises ``RuntimeError`` on first failure.
                            If False, returns a dict of check → success.

        Returns:
            Dict mapping check name to success status (only when
            ``raise_on_error=False``).
        """
        checks: dict[str, bool] = {}
        errors: list[str] = []

        # Android SDK
        for check_name, method, description in [
            ("ANDROID_SDK_ROOT / ANDROID_HOME", EnvironmentManager.get_android_sdk, "Android SDK root"),
            ("platform-tools", EnvironmentManager.get_platform_tools, "Platform Tools"),
            ("adb", EnvironmentManager.get_adb_path, "ADB executable"),
        ]:
            try:
                method()
                checks[check_name] = True
            except RuntimeError as e:
                checks[check_name] = False
                errors.append(str(e))

        # Java
        try:
            EnvironmentManager.get_java_home()
            checks["JAVA_HOME"] = True
        except RuntimeError as e:
            checks["JAVA_HOME"] = False
            errors.append(str(e))

        # Node.js / npm / Appium
        checks["Node.js"] = EnvironmentManager.get_node_path() is not None
        if not checks["Node.js"]:
            errors.append("Node.js not found on PATH.")

        checks["npm"] = EnvironmentManager.get_npm_path() is not None
        if not checks["npm"]:
            errors.append("npm not found on PATH.")

        checks["Appium"] = EnvironmentManager.get_appium_path() is not None
        if not checks["Appium"]:
            errors.append("Appium not found (check npx appium or appium on PATH).")

        checks["UiAutomator2 Driver"] = EnvironmentManager._check_appium_driver_uiautomator2()
        if not checks["UiAutomator2 Driver"]:
            errors.append(
                "UiAutomator2 Appium driver not installed. "
                "Run: npx appium driver install uiautomator2"
            )

        if raise_on_error and errors:
            raise RuntimeError(
                "Environment validation failed:\n  - " + "\n  - ".join(errors)
            )

        return checks

    # ------------------------------------------------------------------
    # Utility
    # ------------------------------------------------------------------

    @staticmethod
    def report() -> str:
        """Generate a human-readable environment report string."""
    @staticmethod
    def _check_appium_driver_uiautomator2() -> bool:
        """Check that the UiAutomator2 Appium driver is installed.

        Returns:
            True if uiautomator2 appears in the installed driver list.
        """
        try:
            import subprocess
            result = subprocess.run(
                ["npx", "appium", "driver", "list", "--installed"],
                capture_output=True, text=True, timeout=30,
            )
            output = (result.stdout + result.stderr).lower()
            return "uiautomator2" in output
        except Exception:
            return False

    @staticmethod
    def report() -> str:
        """Generate a human-readable environment report string.

        Uses only ASCII characters for maximum terminal compatibility
        (avoids UnicodeEncodeError on Windows cp1252 terminals).
        """
        OK = "[OK]"
        FAIL = "[X]"
        lines = [
            "=" * 70,
            "ENVIRONMENT REPORT",
            "=" * 70,
        ]

        try:
            sdk = EnvironmentManager.get_android_sdk()
            lines.append(f"  ANDROID_SDK_ROOT / ANDROID_HOME  {OK}  {sdk}")
        except RuntimeError as e:
            lines.append(f"  ANDROID_SDK_ROOT / ANDROID_HOME  {FAIL}  {e}")

        try:
            pt = EnvironmentManager.get_platform_tools()
            lines.append(f"  Platform Tools                    {OK}  {pt}")
        except RuntimeError:
            lines.append(f"  Platform Tools                    {FAIL}")

        try:
            adb = EnvironmentManager.get_adb_path()
            lines.append(f"  ADB                               {OK}  {adb}")
        except RuntimeError:
            lines.append(f"  ADB                               {FAIL}")

        try:
            bt = EnvironmentManager.get_build_tools()
            lines.append(f"  Build Tools                       {OK}  {bt}")
        except RuntimeError:
            lines.append(f"  Build Tools                       {FAIL}")

        try:
            java = EnvironmentManager.get_java_home()
            lines.append(f"  JAVA_HOME                         {OK}  {java}")
        except RuntimeError as e:
            lines.append(f"  JAVA_HOME                         {FAIL}  {e}")

        node = EnvironmentManager.get_node_path()
        lines.append(f"  Node.js                           {OK if node else FAIL}  {node or 'not found'}")

        npm = EnvironmentManager.get_npm_path()
        lines.append(f"  npm                               {OK if npm else FAIL}  {npm or 'not found'}")

        appium = EnvironmentManager.get_appium_path()
        lines.append(f"  Appium                            {OK if appium else FAIL}  {appium or 'not found'}")

        uia2 = EnvironmentManager._check_appium_driver_uiautomator2()
        lines.append(f"  UiAutomator2 Driver               {OK if uia2 else FAIL}")

        lines.append("=" * 70)
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Malformed environment-variable detection (Task 3)
    # ------------------------------------------------------------------

    @staticmethod
    def detect_malformed_env_vars() -> list[str]:
        """Detect malformed environment variables that break Appium.

        The Appium Node.js server reads environment variables **raw** (it
        does not strip surrounding/embedded quote characters the way the
        Python ``EnvironmentManager`` does). A value such as
        ``"D:\\path\\sdk"`` (with literal double-quotes) therefore makes
        the server report::

            The Android SDK root folder '"D:\\path\\sdk"' does not exist

        This method surfaces those problems so they can be logged and
        fixed by the user. It **never** modifies the environment.

        Returns:
            List of human-readable warning strings (empty when all clean).
        """
        warnings: list[str] = []

        def _check(var: str, label: str) -> None:
            raw = os.environ.get(var)
            if not raw:
                return
            # Detect embedded/surrounding quote characters
            if '"' in raw or "'" in raw:
                warnings.append(
                    f"{var} contains embedded quote characters "
                    f"(value={raw!r}). The Appium server reads this raw and "
                    f"will fail to resolve the {label}. Remove the quotes "
                    f"from the Windows environment variable."
                )
            # Detect non-existent path
            stripped = raw.strip(' "\'')
            if stripped and not os.path.exists(stripped):
                warnings.append(
                    f"{var} points to a path that does not exist: "
                    f"{stripped} ({label})."
                )

        _check("ANDROID_SDK_ROOT", "Android SDK root")
        _check("ANDROID_HOME", "Android SDK root")
        _check("JAVA_HOME", "JDK")

        return warnings

    @staticmethod
    def write_validation_report(path: "str | Path") -> str:
        """Write the environment validation report to *path*.

        Args:
            path: File path to write the report into (typically inside the
                current execution folder, e.g. ``reports/<run_id>/environment_validation.txt``).

        Returns:
            The report text that was written.
        """
        from pathlib import Path as _Path

        report_text = EnvironmentManager.report()
        # Append malformed-env-var diagnostics if present
        malformed = EnvironmentManager.detect_malformed_env_vars()
        if malformed:
            report_text += "\n\nMALFORMED ENVIRONMENT VARIABLES:\n"
            report_text += "\n".join(f"  - {m}" for m in malformed)

        target = _Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(report_text, encoding="utf-8")
        _logger.info("Environment validation report written to %s", target)
        return report_text
