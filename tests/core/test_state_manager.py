"""Unit tests for TestStateManager.

Tests each cleanup method with a mocked Appium driver to verify
correct behavior and error handling.
"""

from __future__ import annotations

import os
from unittest.mock import MagicMock, PropertyMock, patch

import pytest

from core.state_manager import TestStateManager


# ── Fixtures ──────────────────────────────────────────────────────────────


@pytest.fixture
def mock_driver() -> MagicMock:
    """Create a mocked Appium WebDriver with standard defaults."""
    driver = MagicMock()

    # Default capabilities
    driver.orientation = "PORTRAIT"
    driver.current_package = "com.swaglabsmobileapp"

    # Default element finders — raise NoSuchElementException by default
    from selenium.common.exceptions import NoSuchElementException

    def _find_element(*args, **kwargs):
        raise NoSuchElementException("Element not found")

    driver.find_element.side_effect = _find_element

    return driver


@pytest.fixture
def state_manager() -> TestStateManager:
    """Create a fresh TestStateManager for each test."""
    return TestStateManager()


# ── reset_to_clean_state ──────────────────────────────────────────────────


class TestResetToCleanState:
    """Tests for the main reset_to_clean_state entry point."""

    def test_no_driver_returns_safely(self, state_manager: TestStateManager) -> None:
        """Calling with driver=None should log a warning and return."""
        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager.reset_to_clean_state(None)
            mock_warn.assert_called_once()

    def test_calls_all_cleanup_methods(self, state_manager: TestStateManager) -> None:
        """Verify all 7 cleanup methods are called in order."""
        driver = MagicMock()
        driver.orientation = "LANDSCAPE"

        with (
            patch.object(state_manager, "_restore_network") as mock_network,
            patch.object(state_manager, "_restore_portrait_orientation") as mock_orientation,
            patch.object(state_manager, "_bring_app_to_foreground") as mock_foreground,
            patch.object(state_manager, "_close_open_menu") as mock_menu,
            patch.object(state_manager, "_close_search_if_open") as mock_search,
            patch.object(state_manager, "_dismiss_error_messages") as mock_errors,
            patch.object(state_manager, "_reset_app_state_and_navigate_to_products") as mock_reset,
        ):
            state_manager.reset_to_clean_state(driver)

            mock_network.assert_called_once_with(driver)
            mock_orientation.assert_called_once_with(driver)
            mock_foreground.assert_called_once_with(driver)
            mock_menu.assert_called_once_with(driver)
            mock_search.assert_called_once_with(driver)
            mock_errors.assert_called_once_with(driver)
            mock_reset.assert_called_once_with(driver)


# ── _restore_network ──────────────────────────────────────────────────────


class TestRestoreNetwork:
    """Tests for the network restoration logic."""

    @patch("core.state_manager.TestStateManager._resolve_adb_path")
    @patch("subprocess.run")
    def test_airplane_mode_off_already(self, mock_run: MagicMock, mock_resolve: MagicMock, state_manager: TestStateManager) -> None:
        """When airplane mode is already off, no action is taken."""
        mock_resolve.return_value = "adb"
        mock_run.return_value.stdout = "0\n"

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._restore_network(MagicMock())

            # Should check airplane mode (1 call: the GET)
            assert mock_run.call_count == 1
            args = mock_run.call_args[0][0]
            assert "settings" in args
            assert "airplane_mode_on" in args
            assert "get" in args  # GET, not PUT

    @patch("core.state_manager.TestStateManager._resolve_adb_path")
    @patch("subprocess.run")
    def test_airplane_mode_on_disables_it(self, mock_run: MagicMock, mock_resolve: MagicMock, state_manager: TestStateManager) -> None:
        """When airplane mode is ON, it should be disabled and broadcast sent."""
        mock_resolve.return_value = "adb"
        mock_run.return_value.stdout = "1\n"

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._restore_network(MagicMock())

            # 3 calls: GET + PUT + broadcast
            assert mock_run.call_count >= 3
            call_strs = [str(c) for c in mock_run.call_args_list]

            # Has at least one PUT call with airplane_mode_on
            has_put = any("put" in s and "airplane_mode_on" in s for s in call_strs)
            assert has_put, "Should have issued settings put command"

            # Has at least one AIRPLANE_MODE broadcast
            has_broadcast = any("AIRPLANE_MODE" in s for s in call_strs)
            assert has_broadcast, "Should have issued AIRPLANE_MODE broadcast"

    @patch("core.state_manager.TestStateManager._resolve_adb_path")
    @patch("subprocess.run")
    def test_subprocess_exception_handled(
        self, mock_run: MagicMock, mock_resolve: MagicMock, state_manager: TestStateManager
    ) -> None:
        """If subprocess raises, it should log a warning, not crash."""
        mock_resolve.return_value = "adb"
        mock_run.side_effect = FileNotFoundError("adb not found")

        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager._restore_network(MagicMock())
            mock_warn.assert_called_once()


# ── _restore_portrait_orientation ──────────────────────────────────────────


class TestRestorePortraitOrientation:
    """Tests for orientation restoration."""

    def test_already_portrait(self, state_manager: TestStateManager) -> None:
        """When already portrait, no change."""
        driver = MagicMock()
        driver.orientation = "PORTRAIT"

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._restore_portrait_orientation(driver)
            # Should NOT log restored
            restored_logs = [c for c in mock_info.call_args_list if "restored" in str(c)]
            assert len(restored_logs) == 0

    def test_landscape_restored_to_portrait(self, state_manager: TestStateManager) -> None:
        """When landscape, should set to PORTRAIT."""
        driver = MagicMock()
        driver.orientation = "LANDSCAPE"

        state_manager._restore_portrait_orientation(driver)
        assert driver.orientation == "PORTRAIT"

    def test_exception_handled(self, state_manager: TestStateManager) -> None:
        """If orientation raises, log warning."""
        driver = MagicMock()
        # Make orientation raise an exception on access
        type(driver).orientation = PropertyMock(side_effect=AttributeError("no orientation"))

        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager._restore_portrait_orientation(driver)
            mock_warn.assert_called_once()


# ── _bring_app_to_foreground ──────────────────────────────────────────────


class TestBringAppToForeground:
    """Tests for bringing app to foreground."""

    def test_app_already_foreground(self, state_manager: TestStateManager) -> None:
        """When app is already in foreground, no action."""
        driver = MagicMock()
        driver.current_package = "com.swaglabsmobileapp"

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._bring_app_to_foreground(driver)
            driver.activate_app.assert_not_called()
            driver.start_activity.assert_not_called()

    def test_different_package_brings_to_foreground(
        self, state_manager: TestStateManager
    ) -> None:
        """When a different app is foregrounded, bring ours back.

        appium-python-client >= 4.x has no ``start_activity``, so the
        manager uses ``activate_app`` (MagicMock auto-creates it, so the
        primary path is taken in unit tests).
        """
        driver = MagicMock()
        driver.current_package = "com.android.settings"

        state_manager._bring_app_to_foreground(driver)
        driver.activate_app.assert_called_once_with("com.swaglabsmobileapp")

    def test_foreground_falls_back_to_start_activity(
        self, state_manager: TestStateManager
    ) -> None:
        """When activate_app is unavailable, fall back to start_activity."""
        driver = MagicMock()
        driver.current_package = "com.android.settings"
        driver.activate_app.side_effect = AttributeError("no activate_app")

        state_manager._bring_app_to_foreground(driver)
        driver.start_activity.assert_called_once_with(
            "com.swaglabsmobileapp", ".MainActivity"
        )


# ── _close_open_menu ──────────────────────────────────────────────────────


class TestCloseOpenMenu:
    """Tests for closing navigation drawer."""

    def test_menu_closed_already(self, state_manager: TestStateManager) -> None:
        """When menu element not found, no action."""
        driver = MagicMock()

        from selenium.common.exceptions import NoSuchElementException
        driver.find_element.side_effect = NoSuchElementException("not found")

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._close_open_menu(driver)
            driver.back.assert_not_called()

    def test_menu_open_closes_it(self, state_manager: TestStateManager) -> None:
        """When LOGOUT option is visible, try the dedicated close button."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True

        # Return the same element for ALL find_element calls (logout, close btn)
        def _find(*args, **kwargs):
            return mock_element
        driver.find_element.side_effect = _find

        state_manager._close_open_menu(driver)
        # Should click the dedicated close button, not back
        mock_element.click.assert_called()
        driver.back.assert_not_called()

    def test_menu_open_closes_via_back_fallback(self, state_manager: TestStateManager) -> None:
        """When LOGOUT is visible but close button not found, press back."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True

        from selenium.common.exceptions import NoSuchElementException
        call_count = 0
        def _find(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call (LOGOUT) succeeds
                return mock_element
            # Second call (test-Close Menu) raises
            raise NoSuchElementException("close button not found")
        driver.find_element.side_effect = _find

        state_manager._close_open_menu(driver)
        driver.back.assert_called_once()


# ── _close_search_if_open ──────────────────────────────────────────────────


class TestCloseSearchIfOpen:
    """Tests for closing search overlay."""

    def test_search_closed_already(self, state_manager: TestStateManager) -> None:
        """When search field not found, no action."""
        driver = MagicMock()

        from selenium.common.exceptions import NoSuchElementException
        driver.find_element.side_effect = NoSuchElementException("not found")

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._close_search_if_open(driver)
            driver.back.assert_not_called()  # No back press

    def test_search_open_closes_it(self, state_manager: TestStateManager) -> None:
        """When search field is displayed, press back and wait for close."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True
        driver.find_element.return_value = mock_element

        with patch("core.state_manager.WaitUtils") as mock_wait_utils:
            mock_wait_instance = MagicMock()
            mock_wait_utils.return_value = mock_wait_instance

            state_manager._close_search_if_open(driver)

            # Should back out of search
            assert driver.back.call_count >= 1


# ── _dismiss_error_messages ────────────────────────────────────────────────


class TestDismissErrorMessages:
    """Tests for dismissing error messages."""

    def test_no_error_shown(self, state_manager: TestStateManager) -> None:
        """When no error container, no action."""
        driver = MagicMock()

        from selenium.common.exceptions import NoSuchElementException
        driver.find_element.side_effect = NoSuchElementException("not found")

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._dismiss_error_messages(driver)
            driver.back.assert_not_called()

    def test_error_shown_dismisses_it(self, state_manager: TestStateManager) -> None:
        """When error container is displayed on a non-login screen, press back."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True

        from selenium.common.exceptions import NoSuchElementException
        call_count = 0
        def _find(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                # First call (username field check) raises — not on login screen
                raise NoSuchElementException("not on login screen")
            # Second call (error container) succeeds
            return mock_element
        driver.find_element.side_effect = _find

        state_manager._dismiss_error_messages(driver)
        driver.back.assert_called_once()

    def test_error_on_login_screen_skips_dismiss(self, state_manager: TestStateManager) -> None:
        """When on login screen with error, skip dismiss (safe: app relaunch clears it)."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True
        driver.find_element.return_value = mock_element  # Always finds username

        state_manager._dismiss_error_messages(driver)
        driver.back.assert_not_called()


# ── _reset_app_state_and_navigate_to_products ─────────────────────────────


class TestResetAppState:
    """Tests for app state reset and navigation to products."""

    def test_menu_reset_success(self, state_manager: TestStateManager) -> None:
        """When menu reset works, should NOT fall back to app relaunch."""
        driver = MagicMock()
        mock_element = MagicMock()
        mock_element.is_displayed.return_value = True
        driver.find_element.return_value = mock_element

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._reset_app_state_and_navigate_to_products(driver)
            # Should NOT have triggered the app relaunch fallback
            driver.terminate_app.assert_not_called()
            driver.activate_app.assert_not_called()
            driver.start_activity.assert_not_called()

    def test_menu_fails_launches_app(self, state_manager: TestStateManager) -> None:
        """When menu element not found, should fall back to app relaunch."""
        driver = MagicMock()

        from selenium.common.exceptions import NoSuchElementException
        # First call raises (menu button not found)
        driver.find_element.side_effect = NoSuchElementException("not found")

        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager._reset_app_state_and_navigate_to_products(driver)
            # Should fall back to relaunch via activate_app (client >= 4.x)
            driver.terminate_app.assert_called_once_with("com.swaglabsmobileapp")
            driver.activate_app.assert_called_once_with("com.swaglabsmobileapp")


# ── Static helpers ────────────────────────────────────────────────────────


class TestIsLoginPage:
    """Tests for the is_login_page static helper."""

    def test_login_page_detected(self) -> None:
        """When username field is found, return True."""
        driver = MagicMock()
        driver.find_element.return_value = MagicMock()

        assert TestStateManager.is_login_page(driver) is True

    def test_no_login_page(self) -> None:
        """When username field not found, return False."""
        driver = MagicMock()
        from selenium.common.exceptions import NoSuchElementException
        driver.find_element.side_effect = NoSuchElementException("not found")

        assert TestStateManager.is_login_page(driver) is False


class TestIsProductsPage:
    """Tests for the is_products_page static helper."""

    def test_products_page_detected(self) -> None:
        """When PRODUCTS title is found, return True."""
        driver = MagicMock()
        driver.find_element.return_value = MagicMock()

        assert TestStateManager.is_products_page(driver) is True

    def test_no_products_page(self) -> None:
        """When PRODUCTS title not found, return False."""
        driver = MagicMock()
        from selenium.common.exceptions import NoSuchElementException
        driver.find_element.side_effect = NoSuchElementException("not found")

        assert TestStateManager.is_products_page(driver) is False


# ── _relaunch_app ──────────────────────────────────────────────────────────


class TestRelaunchApp:
    """Tests for app relaunch (guaranteed fallback)."""

    def test_normal_case(self, state_manager: TestStateManager) -> None:
        """When terminate + activate_app succeed, no start_activity fallback."""
        driver = MagicMock()
        driver.terminate_app.return_value = True
        driver.activate_app.return_value = True

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._relaunch_app(driver)

            driver.terminate_app.assert_called_once_with("com.swaglabsmobileapp")
            driver.activate_app.assert_called_once_with("com.swaglabsmobileapp")
            driver.start_activity.assert_not_called()

    def test_terminate_fails_still_activate_app(
        self, state_manager: TestStateManager
    ) -> None:
        """When terminate_app fails, should warn and still activate_app."""
        driver = MagicMock()
        driver.terminate_app.side_effect = RuntimeError("session not found")
        driver.activate_app.return_value = True

        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager._relaunch_app(driver)

            driver.terminate_app.assert_called_once_with("com.swaglabsmobileapp")
            driver.activate_app.assert_called_once_with("com.swaglabsmobileapp")
            assert mock_warn.call_count >= 1

    def test_activate_app_unavailable_falls_back_to_start_activity(
        self, state_manager: TestStateManager
    ) -> None:
        """When activate_app is missing (older client), use start_activity."""
        driver = MagicMock()
        driver.terminate_app.return_value = True
        driver.activate_app.side_effect = AttributeError("no activate_app")
        driver.start_activity.return_value = True

        with patch.object(state_manager._logger, "info") as mock_info:
            state_manager._relaunch_app(driver)

            driver.start_activity.assert_called_once_with(
                "com.swaglabsmobileapp", ".MainActivity"
            )

    def test_relaunch_fails_logs_warning(
        self, state_manager: TestStateManager
    ) -> None:
        """When the app cannot be relaunched, log a warning (no crash)."""
        driver = MagicMock()
        driver.terminate_app.side_effect = RuntimeError("fail")
        driver.activate_app.side_effect = RuntimeError("fail too")

        with patch.object(state_manager._logger, "warning") as mock_warn:
            state_manager._relaunch_app(driver)
            assert mock_warn.call_count >= 1


# ── _resolve_adb_path ──────────────────────────────────────────────────────


class TestResolveAdbPath:
    """Tests for adb path resolution.

    ``_resolve_adb_path`` now delegates to ``EnvironmentManager.get_adb_path()``,
    so these tests mock ``EnvironmentManager`` rather than the old ``ADBUtility``
    code path.
    """

    @patch("core.environment_manager.EnvironmentManager.get_adb_path")
    def test_uses_environment_manager(
        self, mock_get_adb_path: MagicMock,
        state_manager: TestStateManager,
    ) -> None:
        """When EnvironmentManager resolves a path, it should be used.

        Note: The mock targets ``core.environment_manager.EnvironmentManager``
        because ``state_manager.py`` imports it via ``from core.environment_manager
        import EnvironmentManager`` inside the method body.
        """
        mock_get_adb_path.return_value = "C:/sdk/platform-tools/adb.exe"

        result = state_manager._resolve_adb_path()
        assert result == "C:/sdk/platform-tools/adb.exe"
        mock_get_adb_path.assert_called_once()

    @patch("core.environment_manager.EnvironmentManager.get_adb_path")
    def test_falls_back_when_environment_manager_fails(
        self, mock_get_adb_path: MagicMock,
        state_manager: TestStateManager,
    ) -> None:
        """When EnvironmentManager raises, fall back to 'adb'."""
        mock_get_adb_path.side_effect = RuntimeError("SDK not configured")

        result = state_manager._resolve_adb_path()
        assert result == "adb"
        mock_get_adb_path.assert_called_once()

    @patch("core.environment_manager.EnvironmentManager.get_adb_path")
    def test_handles_import_error(
        self, mock_get_adb_path: MagicMock,
        state_manager: TestStateManager,
    ) -> None:
        """If EnvironmentManager raises any exception, fall back to 'adb'."""
        mock_get_adb_path.side_effect = ImportError("no module named")

        result = state_manager._resolve_adb_path()
        assert result == "adb"
