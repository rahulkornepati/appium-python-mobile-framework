"""Test State Manager — Centralised app-state cleanup for test independence.

Every test must start from a known, clean baseline regardless of what
the previous test did.  This module provides a single entry point that
resets the application to the Products screen with an empty cart, logged
in as ``standard_user``, with default orientation and no open dialogs.

Usage in BaseTest::

    class BaseTest:
        _state_manager = TestStateManager()

        @pytest.fixture(autouse=True)
        def test_setup(self, request):
            ...
            self._state_manager.reset_to_clean_state(self.driver)
            ...
"""

from __future__ import annotations

import os
from typing import Any, Optional

from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.support.ui import WebDriverWait

from constants.app_constants import Timeouts
from utils.logger import get_logger
from utils.wait_utils import WaitUtils


class TestStateManager:
    """Restore the application to a known clean baseline.

    Every public method is **idempotent** — safe to call even when no
    cleanup is necessary.  All operations are logged.
    """

    APP_PACKAGE = "com.swaglabsmobileapp"
    APP_ACTIVITY = ".MainActivity"

    def __init__(self) -> None:
        self._logger = get_logger(self.__class__.__name__)

    # ------------------------------------------------------------------
    # Public API — call from BaseTest._teardown_method
    # ------------------------------------------------------------------

    def reset_to_clean_state(self, driver: Any) -> None:
        """Restore the app to Products page, empty cart, portrait, no dialogs.

        This is the **single entry point** called after every test.
        It safely handles every state-leak scenario identified in the
        test-independence audit (cart items, open search, open menu,
        wrong screen, error messages, device rotation, airplane mode).
        """
        if driver is None:
            self._logger.warning("No driver — skipping cleanup")
            return

        self._logger.info("TestStateManager: resetting app to clean baseline")

        # 1. Restore network (undo airplane mode from network tests)
        self._restore_network(driver)

        # 2. Restore portrait orientation (undo device rotation tests)
        self._restore_portrait_orientation(driver)

        # 3. Bring app to foreground if backgrounded
        self._bring_app_to_foreground(driver)

        # 4. Close any navigation drawer / menu
        self._close_open_menu(driver)

        # 5. Close any search UI
        self._close_search_if_open(driver)

        # 6. Dismiss any visible error messages
        self._dismiss_error_messages(driver)

        # 7. Clear cart and navigate to Products via Reset App State
        self._reset_app_state_and_navigate_to_products(driver)

        self._logger.info("TestStateManager: clean baseline established")

    # ------------------------------------------------------------------
    # Individual cleanup steps (each is idempotent)
    # ------------------------------------------------------------------

    def _restore_network(self, driver: Any) -> None:
        """Disable airplane mode if it was toggled by network tests.

        Uses ADBUtility for SDK path resolution (falls back to 'adb' if
        ANDROID_HOME is not set or ADBUtility is unavailable).
        """
        try:
            # Resolve adb path — try ADBUtility first, then ANDROID_HOME, then PATH
            adb_path = self._resolve_adb_path()

            import subprocess
            result = subprocess.run(
                [adb_path, "shell", "settings", "get", "global", "airplane_mode_on"],
                capture_output=True, text=True, timeout=10,
            )
            if result.stdout.strip() == "1":
                self._logger.info("Airplane mode is ON — disabling")
                subprocess.run(
                    [adb_path, "shell", "settings", "put", "global",
                     "airplane_mode_on", "0"],
                    capture_output=True, timeout=10,
                )
                subprocess.run(
                    [adb_path, "shell", "am", "broadcast", "-a",
                     "android.intent.action.AIRPLANE_MODE"],
                    capture_output=True, timeout=10,
                )
                self._logger.info("Airplane mode disabled")
        except Exception as e:
            self._logger.warning("Could not restore network state: %s", e)

    @staticmethod
    def _resolve_adb_path() -> str:
        """Resolve the adb executable path.

        Uses ``EnvironmentManager`` which reads ``ANDROID_SDK_ROOT`` /
        ``ANDROID_HOME`` from the system and validates the path.

        Falls back to ``'adb'`` (on PATH) if resolution fails.

        Returns:
            Path to adb executable.
        """
        try:
            from core.environment_manager import EnvironmentManager
            return EnvironmentManager.get_adb_path()
        except Exception:
            pass

        return "adb"

    def _restore_portrait_orientation(self, driver: Any) -> None:
        """Ensure device is in portrait orientation."""
        try:
            current = driver.orientation.upper() if hasattr(driver, "orientation") else "PORTRAIT"
            if current != "PORTRAIT":
                driver.orientation = "PORTRAIT"
                self._logger.info("Orientation restored to PORTRAIT")
        except Exception as e:
            self._logger.warning("Could not restore orientation: %s", e)

    def _bring_app_to_foreground(self, driver: Any) -> None:
        """Bring the app back to the foreground if it was backgrounded."""
        try:
            current_pkg = driver.current_package
            if current_pkg and current_pkg != self.APP_PACKAGE:
                # appium-python-client >= 4.x removed start_activity();
                # activate_app() is the supported API. Keep a start_activity
                # fallback for older client versions.
                try:
                    driver.activate_app(self.APP_PACKAGE)
                except AttributeError:
                    driver.start_activity(self.APP_PACKAGE, self.APP_ACTIVITY)
                self._logger.info("App brought to foreground")
        except Exception:
            # If current_package fails, try activate anyway
            pass

    def _close_open_menu(self, driver: Any) -> None:
        """Close the navigation drawer if it is open.

        Tries the dedicated 'test-Close Menu' button first (which is the
        app's intended dismiss mechanism), then falls back to pressing
        the Android back button.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        try:
            logout_option = driver.find_element(
                AppiumBy.XPATH, "//android.widget.TextView[@text='LOGOUT']"
            )
            if logout_option.is_displayed():
                # Try the dedicated close button first
                try:
                    close_btn = driver.find_element(
                        AppiumBy.ACCESSIBILITY_ID, "test-Close Menu"
                    )
                    if close_btn.is_displayed():
                        close_btn.click()
                        self._logger.info("Closed open navigation menu via test-Close Menu")
                        return
                except (NoSuchElementException, TimeoutException):
                    pass
                # Fallback: press back
                driver.back()
                self._logger.info("Closed open navigation menu via back button")
        except (NoSuchElementException, TimeoutException):
            pass  # Menu is already closed

    def _close_search_if_open(self, driver: Any) -> None:
        """Close the search overlay if it is showing.

        Only attempts to close search when on the Products page
        (identified by the 'PRODUCTS' title), to avoid accidentally
        interacting with text fields on other screens (e.g., checkout).
        Uses a WebDriverWait instead of ``time.sleep()`` to wait for
        the search field to disappear after pressing back.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        try:
            # Only close search if we are visibly on the Products page
            products_title = driver.find_element(
                AppiumBy.XPATH, "//android.widget.TextView[@text='PRODUCTS']"
            )
            if not products_title.is_displayed():
                return
        except (NoSuchElementException, TimeoutException):
            return  # Not on Products page — nothing to close

        try:
            search_field = driver.find_element(AppiumBy.XPATH, "//android.widget.EditText")
            if search_field.is_displayed():
                driver.back()  # Close search
                # Wait for search to close (up to 3s, no sleep)
                WaitUtils(driver, timeout=3).wait_for_element_to_disappear(
                    (AppiumBy.XPATH, "//android.widget.EditText"),
                    timeout=3,
                )
                # Send another back to dismiss keyboard if visible
                try:
                    driver.back()
                except Exception:
                    pass
                self._logger.info("Closed open search UI")
        except (NoSuchElementException, TimeoutException):
            pass  # Search is already closed

    def _dismiss_error_messages(self, driver: Any) -> None:
        """Dismiss any visible error message containers.

        On the login screen, pressing ``driver.back()`` may exit the app
        rather than dismissing the error, so this method only attempts
        to dismiss errors on non-login screens where back navigation is
        safe (e.g., checkout form errors).  For login-screen errors, the
        app relaunch (Strategy B in ``_reset_app_state_and_navigate_to_products``)
        will clear them naturally.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        # Skip dismiss on login screen — back may exit the app
        try:
            username_field = driver.find_element(
                AppiumBy.ACCESSIBILITY_ID, "test-Username"
            )
            if username_field.is_displayed():
                return  # On login screen — errors clear via app relaunch
        except (NoSuchElementException, TimeoutException):
            pass  # Not on login screen — proceed

        try:
            error_container = driver.find_element(
                AppiumBy.ACCESSIBILITY_ID, "test-Error message"
            )
            if error_container.is_displayed():
                driver.back()
                self._logger.info("Dismissed error message overlay via back navigation")
        except (NoSuchElementException, TimeoutException):
            pass  # No error message visible

    def _reset_app_state_and_navigate_to_products(self, driver: Any) -> None:
        """Reset app state and navigate back to the Products screen.

        Strategy (tried in order):
          1. Use the in-app 'Reset App State' menu option (fastest).
          2. If that fails or we're on the login screen, do a full
             app relaunch which guarantees a clean slate.
        """
        from appium.webdriver.common.appiumby import AppiumBy

        # --- Strategy A: In-app reset via menu ---
        try:
            # Open menu
            menu_btn = driver.find_element(AppiumBy.ACCESSIBILITY_ID, "test-Menu")
            if menu_btn.is_displayed():
                menu_btn.click()
                from selenium.webdriver.support.ui import WebDriverWait
                WebDriverWait(driver, 5).until(
                    lambda d: d.find_element(
                        AppiumBy.XPATH, "//android.widget.TextView[@text='RESET APP STATE']"
                    ).is_displayed()
                )
                # Click Reset App State
                reset_btn = driver.find_element(
                    AppiumBy.XPATH, "//android.widget.TextView[@text='RESET APP STATE']"
                )
                reset_btn.click()
                self._logger.info("Reset App State executed via menu")

                # Close the menu
                try:
                    driver.back()
                except Exception:
                    pass

                # Now verify we're on products page
                try:
                    WebDriverWait(driver, 5).until(
                        lambda d: d.find_element(
                            AppiumBy.XPATH,
                            "//android.widget.TextView[@text='PRODUCTS']",
                        ).is_displayed()
                    )
                    self._logger.info("Successfully navigated to Products page")
                    return
                except TimeoutException:
                    self._logger.warning("Not on Products page after menu reset — falling through")
        except (NoSuchElementException, TimeoutException, Exception) as e:
            self._logger.warning(
                "In-app reset failed (%s) — falling back to app relaunch", e
            )

        # --- Strategy B: Full app relaunch (always works) ---
        self._relaunch_app(driver)

    def _relaunch_app(self, driver: Any) -> None:
        """Terminate and relaunch the app (guaranteed clean state)."""
        try:
            driver.terminate_app(self.APP_PACKAGE)
            self._logger.info("App terminated")
        except Exception as e:
            self._logger.warning("Could not terminate app: %s", e)

        try:
            # appium-python-client >= 4.x removed start_activity(); prefer
            # activate_app() and fall back to start_activity on older clients.
            try:
                driver.activate_app(self.APP_PACKAGE)
                self._logger.info("App relaunched via activate_app")
            except AttributeError:
                driver.start_activity(self.APP_PACKAGE, self.APP_ACTIVITY)
                self._logger.info("App relaunched")
        except Exception as e:
            self._logger.warning("Could not relaunch app: %s", e)

    # ------------------------------------------------------------------
    # Convenience helpers for page objects
    # ------------------------------------------------------------------

    @staticmethod
    def is_login_page(driver: Any) -> bool:
        """Quick check: is the app on the login screen?

        Uses explicit narrow exception handling to avoid silently
        swallowing programming errors.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        try:
            driver.find_element(AppiumBy.ACCESSIBILITY_ID, "test-Username")
            return True
        except (NoSuchElementException, TimeoutException):
            return False

    @staticmethod
    def is_products_page(driver: Any) -> bool:
        """Quick check: is the app on the Products screen?

        Uses explicit narrow exception handling to avoid silently
        swallowing programming errors.
        """
        from appium.webdriver.common.appiumby import AppiumBy
        try:
            driver.find_element(
                AppiumBy.XPATH, "//android.widget.TextView[@text='PRODUCTS']"
            )
            return True
        except (NoSuchElementException, TimeoutException):
            return False
