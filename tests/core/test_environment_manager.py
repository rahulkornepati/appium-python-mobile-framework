"""Unit tests for ``EnvironmentManager``.

Tests that every public method correctly:
  - Reads from ``os.environ`` (priority ANDROID_SDK_ROOT > ANDROID_HOME)
  - Strips embedded quotes from env var values
  - Validates that resolved paths exist
  - Falls back correctly (adb on PATH, Node on PATH, etc.)
  - Raises ``RuntimeError`` with descriptive messages when resolution fails
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

import pytest

from core.environment_manager import EnvironmentManager


# =============================================================================
# Fixtures
# =============================================================================


@pytest.fixture
def mock_sdk_path(tmp_path: pytest.TempPathFactory) -> str:
    """Create a temporary directory simulating an Android SDK root."""
    sdk = tmp_path / "android-sdk"
    sdk.mkdir()
    (sdk / "platform-tools").mkdir()
    (sdk / "build-tools").mkdir()
    (sdk / "build-tools" / "34.0.0").mkdir()
    (sdk / "platforms").mkdir()
    (sdk / "emulator").mkdir()
    # Create adb.exe
    adb = sdk / "platform-tools" / "adb.exe"
    adb.write_text("fake adb")
    # Create aapt.exe in build-tools
    aapt = sdk / "build-tools" / "34.0.0" / "aapt.exe"
    aapt.write_text("fake aapt")
    return str(sdk)


@pytest.fixture
def mock_java_home(tmp_path: pytest.TempPathFactory) -> str:
    """Create a temporary directory simulating a JDK installation."""
    jdk = tmp_path / "jdk-17"
    (jdk / "bin").mkdir(parents=True)
    java = jdk / "bin" / "java.exe"
    java.write_text("fake java")
    return str(jdk)


# =============================================================================
# Tests for get_android_sdk()
# =============================================================================


class TestGetAndroidSdk:
    def test_reads_andorid_sdk_root(self, mock_sdk_path: str) -> None:
        """ANDROID_SDK_ROOT is read correctly."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": mock_sdk_path}, clear=True):
            result = EnvironmentManager.get_android_sdk()
            assert result == mock_sdk_path

    def test_falls_back_to_andorid_home(self, mock_sdk_path: str) -> None:
        """Falls back to ANDROID_HOME when ANDROID_SDK_ROOT is not set."""
        with patch.dict(
            os.environ,
            {"ANDROID_HOME": mock_sdk_path},
            clear=True,
        ):
            result = EnvironmentManager.get_android_sdk()
            assert result == mock_sdk_path

    def test_prioritises_andorid_sdk_root(self, mock_sdk_path: str, tmp_path: pytest.TempPathFactory) -> None:
        """ANDROID_SDK_ROOT takes priority over ANDROID_HOME."""
        other_sdk = str(tmp_path / "other-sdk")
        os.makedirs(other_sdk)
        with patch.dict(
            os.environ,
            {"ANDROID_SDK_ROOT": mock_sdk_path, "ANDROID_HOME": other_sdk},
            clear=True,
        ):
            result = EnvironmentManager.get_android_sdk()
            assert result == mock_sdk_path

    def test_strips_embedded_quotes(self, mock_sdk_path: str) -> None:
        """Embedded double quotes in the env var value are stripped."""
        with patch.dict(
            os.environ,
            {"ANDROID_HOME": f'"{mock_sdk_path}"'},
            clear=True,
        ):
            result = EnvironmentManager.get_android_sdk()
            assert result == mock_sdk_path
            assert not result.startswith('"')

    @pytest.mark.parametrize("bad_val", ["", "  "])
    def test_raises_on_missing(self, bad_val: str) -> None:
        """Raises RuntimeError when neither env var is set."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": bad_val, "ANDROID_HOME": ""}, clear=True):
            with pytest.raises(RuntimeError, match="ANDROID_SDK_ROOT|ANDROID_HOME"):
                EnvironmentManager.get_android_sdk()

    def test_raises_on_nonexistent(self, tmp_path: pytest.TempPathFactory) -> None:
        """Raises RuntimeError when the SDK path does not exist."""
        fake = str(tmp_path / "nonexistent")
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": fake}, clear=True):
            with pytest.raises(RuntimeError, match="does not exist"):
                EnvironmentManager.get_android_sdk()


# =============================================================================
# Tests for get_platform_tools() and get_adb_path()
# =============================================================================


class TestGetPlatformToolsAndAdb:
    def test_platform_tools_resolved(self, mock_sdk_path: str) -> None:
        """platform-tools path is correctly resolved."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": mock_sdk_path}, clear=True):
            pt = EnvironmentManager.get_platform_tools()
            assert pt.endswith("platform-tools")
            assert os.path.isdir(pt)

    def test_platform_tools_raises_on_missing(self, tmp_path: pytest.TempPathFactory) -> None:
        """Raises RuntimeError when platform-tools is missing."""
        sdk = tmp_path / "sdk"
        sdk.mkdir()
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": str(sdk)}, clear=True):
            with pytest.raises(RuntimeError, match="platform-tools"):
                EnvironmentManager.get_platform_tools()

    def test_adb_path_found(self, mock_sdk_path: str) -> None:
        """adb.exe is found in platform-tools."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": mock_sdk_path}, clear=True):
            adb = EnvironmentManager.get_adb_path()
            assert adb.endswith("adb.exe")
            assert os.path.isfile(adb)

    def test_adb_falls_back_to_path(self) -> None:
        """When SDK is not configured, adb falls back to PATH."""
        with patch.dict(os.environ, {}, clear=True):
            with patch("shutil.which", return_value="/usr/bin/adb"):
                result = EnvironmentManager.get_adb_path()
                assert result == "/usr/bin/adb"

    def test_adb_raises_when_not_found(self) -> None:
        """Raises RuntimeError when adb cannot be found anywhere."""
        with patch.dict(os.environ, {}, clear=True):
            with patch("shutil.which", return_value=None):
                with pytest.raises(RuntimeError, match="adb executable"):
                    EnvironmentManager.get_adb_path()


# =============================================================================
# Tests for get_build_tools() and get_aapt_path()
# =============================================================================


class TestGetBuildTools:
    def test_build_tools_latest_version(self, mock_sdk_path: str) -> None:
        """Returns the latest build-tools version."""
        # Add an older version too
        bt = os.path.join(mock_sdk_path, "build-tools")
        os.makedirs(os.path.join(bt, "33.0.0"), exist_ok=True)
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": mock_sdk_path}, clear=True):
            result = EnvironmentManager.get_build_tools()
            assert "34.0.0" in result  # Latest

    def test_build_tools_raises_on_missing(self) -> None:
        """Raises RuntimeError when build-tools directory is missing."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": "/nonexistent"}, clear=True):
            with pytest.raises(RuntimeError):
                EnvironmentManager.get_build_tools()

    def test_aapt_found(self, mock_sdk_path: str) -> None:
        """aapt.exe is found in latest build-tools."""
        with patch.dict(os.environ, {"ANDROID_SDK_ROOT": mock_sdk_path}, clear=True):
            aapt = EnvironmentManager.get_aapt_path()
            assert aapt is not None
            assert aapt.endswith("aapt.exe")


# =============================================================================
# Tests for get_java_home()
# =============================================================================


class TestGetJavaHome:
    def test_java_home_read(self, mock_java_home: str) -> None:
        """JAVA_HOME is read correctly."""
        with patch.dict(os.environ, {"JAVA_HOME": mock_java_home}, clear=True):
            result = EnvironmentManager.get_java_home()
            assert result == mock_java_home

    def test_strips_embedded_quotes(self, mock_java_home: str) -> None:
        """Embedded quotes in JAVA_HOME are stripped."""
        with patch.dict(os.environ, {"JAVA_HOME": f'"{mock_java_home}"'}, clear=True):
            result = EnvironmentManager.get_java_home()
            assert result == mock_java_home
            assert not result.startswith('"')

    def test_raises_on_missing(self) -> None:
        """Raises RuntimeError when JAVA_HOME is not set."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(RuntimeError, match="JAVA_HOME"):
                EnvironmentManager.get_java_home()

    def test_raises_on_nonexistent(self) -> None:
        """Raises RuntimeError when JAVA_HOME path does not exist."""
        with patch.dict(os.environ, {"JAVA_HOME": "/nonexistent/path"}, clear=True):
            with pytest.raises(RuntimeError, match="does not exist"):
                EnvironmentManager.get_java_home()


# =============================================================================
# Tests for Node.js / npm / Appium resolution
# =============================================================================


class TestGetNodePaths:
    def test_node_found(self) -> None:
        """Node.js path resolved via shutil.which."""
        with patch("shutil.which", return_value="/usr/bin/node"):
            result = EnvironmentManager.get_node_path()
            assert result == "/usr/bin/node"

    def test_node_not_found(self) -> None:
        """Returns None when node is not on PATH."""
        with patch("shutil.which", return_value=None):
            result = EnvironmentManager.get_node_path()
            assert result is None

    def test_npm_found(self) -> None:
        """npm path resolved via shutil.which."""
        with patch("shutil.which", return_value="/usr/bin/npm"):
            result = EnvironmentManager.get_npm_path()
            assert result == "/usr/bin/npm"

    def test_npm_not_found(self) -> None:
        """Returns None when npm is not on PATH."""
        with patch("shutil.which", return_value=None):
            result = EnvironmentManager.get_npm_path()
            assert result is None


class TestGetAppiumPath:
    @patch("shutil.which", return_value="/usr/bin/npx")
    def test_found_via_npx(self, mock_which: MagicMock) -> None:
        """Appium found via npx appium --version."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "2.11.0\n"
            result = EnvironmentManager.get_appium_path()
            assert result is not None
            assert "npx" in result

    @patch("shutil.which")
    def test_found_via_appium_direct(self, mock_which: MagicMock) -> None:
        """Falls back to appium directly when npx fails."""
        mock_which.side_effect = lambda x: "/usr/bin/appium" if x == "appium" else None
        result = EnvironmentManager.get_appium_path()
        assert result == "/usr/bin/appium"

    @patch("shutil.which", return_value=None)
    def test_not_found(self, mock_which: MagicMock) -> None:
        """Returns None when neither npx nor appium is on PATH."""
        result = EnvironmentManager.get_appium_path()
        assert result is None


# =============================================================================
# Tests for validate_all()
# =============================================================================


class TestValidateAll:
    def test_raises_on_failure(self) -> None:
        """Raises RuntimeError when critical env vars are missing."""
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(RuntimeError, match="Environment validation failed"):
                EnvironmentManager.validate_all(raise_on_error=True)

    def test_returns_results_on_no_raise(self) -> None:
        """Returns check results dict when raise_on_error=False."""
        with patch.dict(os.environ, {}, clear=True):
            results = EnvironmentManager.validate_all(raise_on_error=False)
            assert isinstance(results, dict)
            assert results.get("ANDROID_SDK_ROOT / ANDROID_HOME") is False

    def test_all_pass_when_configured(self, mock_sdk_path: str, mock_java_home: str) -> None:
        """All checks pass when environment is properly configured."""
        with patch.dict(
            os.environ,
            {
                "ANDROID_SDK_ROOT": mock_sdk_path,
                "JAVA_HOME": mock_java_home,
            },
            clear=True,
        ):
            with patch("shutil.which", return_value="/usr/bin/node"):
                with patch("subprocess.run") as mock_run:
                    mock_run.return_value.returncode = 0
                    mock_run.return_value.stdout = "2.11.0\n"
                    results = EnvironmentManager.validate_all(raise_on_error=False)
                    assert results.get("ANDROID_SDK_ROOT / ANDROID_HOME") is True
                    assert results.get("platform-tools") is True
                    assert results.get("adb") is True
                    assert results.get("JAVA_HOME") is True


# =============================================================================
# Tests for report()
# =============================================================================


class TestReport:
    def test_returns_string(self) -> None:
        """report() returns a non-empty string."""
        with patch.dict(os.environ, {}, clear=True):
            report = EnvironmentManager.report()
            assert isinstance(report, str)
            assert len(report) > 50
            assert "ENVIRONMENT REPORT" in report
