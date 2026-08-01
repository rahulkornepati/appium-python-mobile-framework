"""Base Test class that all test classes should inherit from.

Provides setup and teardown methods for test execution including
driver initialization, test data loading, and utility access.

The ``TestStateManager`` runs after every test to restore the app to
a clean baseline (Products page, empty cart, portrait orientation,
no open menus / search / dialogs, network restored).  This guarantees
TRUE test independence — tests can run in any order, individually, or
in parallel.

Note: Screenshot capture on failure is now handled by the TestListener
(pytest_runtest_makereport hook), so BaseTest does NOT duplicate it.
"""

import os
from datetime import datetime
from typing import Any, Dict, Optional

import pytest
from appium.webdriver import Remote

from config.config_reader import ConfigReader
from core.driver_manager import DriverManager
from core.state_manager import TestStateManager
from utils.logger import get_logger
from utils.screenshot_utils import ScreenshotUtils
from utils.yaml_reader import YamlReader
from utils.json_reader import JsonReader
from utils.excel_reader import ExcelReader


class BaseTest:
    """Base class for all test classes.

    Handles test lifecycle:
    - Driver setup before each test
    - TestStateManager cleanup after each test (restores clean baseline)
    - Test data loading (YAML, JSON, Excel)
    - Navigation helpers

    Screenshot capture on failure is delegated to the TestListener
    pytest_runtest_makereport hook (see listeners/test_listener.py).
    """

    driver: Optional[Remote] = None
    driver_manager = DriverManager()
    config = ConfigReader()
    logger = get_logger(__name__)
    screenshot_utils = ScreenshotUtils()
    yaml_reader = YamlReader()
    json_reader = JsonReader()
    excel_reader = ExcelReader()
    _state_manager = TestStateManager()

    @pytest.fixture(autouse=True)
    def test_setup(self, request: Any) -> None:
        """Setup fixture that runs before each test method.

        Initializes the driver and stores test metadata.
        The TestListener's pytest_runtest_makereport hook handles
        screenshot capture on failure.
        """
        self._test_name = request.node.name
        self._test_node = request.node
        self._start_time = datetime.now()

        self.logger.info("=" * 80)
        self.logger.info(f"TEST START: {self._test_name}")
        self.logger.info(f"TEST FILE: {request.module.__name__}")
        self.logger.info(f"TEST CLASS: {type(self).__name__}")
        self.logger.info("=" * 80)

        # Initialize driver
        self._init_driver()

        # Subclass hook for additional setup (e.g., pre-login)
        self._after_setup()

        yield

        # Teardown — screenshot capture is handled by the listener hook
        self._teardown_method()

    def _after_setup(self) -> None:
        """Hook for subclasses to add custom setup after driver init.

        Override this method in test subclasses that need to perform
        additional setup (e.g., logging in) before each test.
        """
        pass

    def _init_driver(self) -> None:
        """Initialize the Appium driver for the test (self-healing).

        If driver creation fails due to a lost/dead Appium session
        (socket hang up / dead uiautomator2 instrumentation), the session is
        recovered once (cleanup + reconnect) before giving up — preventing
        one dead session from cascading through the rest of the run.
        """
        from core.session_recovery import SessionRecoveryManager

        device_udid = os.getenv("DEVICE_UDID", "")
        try:
            self.driver = self.driver_manager.create_driver(
                device_udid=device_udid
            )
            self.logger.info("Driver initialized successfully")
        except Exception as e:
            if SessionRecoveryManager.is_session_loss_error(e):
                self.logger.warning(
                    f"Session loss during driver init: {e} — attempting recovery once"
                )
                try:
                    self.driver = self.driver_manager.recover_driver(
                        device_udid=device_udid
                    )
                    self.logger.info(
                        "Driver recovered after session loss (init)"
                    )
                    return
                except Exception as exc:
                    self.logger.error(
                        f"Driver recovery after session loss failed: {exc}"
                    )
                    pytest.fail(
                        f"Driver initialization failed after session recovery: {exc}"
                    )
            self.logger.error(f"Failed to initialize driver: {e}")
            pytest.fail(f"Driver initialization failed: {e}")

    def _teardown_method(self) -> None:
        """Teardown after each test method.

        Two responsibilities:
          1. Restore the app to a clean baseline via TestStateManager
             so the next test starts from a known state (TRUE independence).
          2. Quit the driver and log elapsed time.

        Note: Screenshot capture on failure is handled by the
        TestListener hook, which runs BEFORE this method.

        Session-loss guard: if the Appium session died mid-test (socket hang
        up / instrumentation crash), the state-reset steps would themselves
        raise on every driver call — turning one dead session into N
        failures.  In that case the reset is skipped and the dead driver is
        simply quit; the next test reconnects a fresh session (see
        ``_init_driver`` recovery).
        """
        # --- Step 1: Reset app to clean baseline (only if session is alive) ---
        session_alive = (
            self.driver is not None
            and self.driver_manager.is_driver_active()
        )
        if session_alive:
            try:
                self._state_manager.reset_to_clean_state(self.driver)
            except Exception as exc:
                self.logger.warning(
                    f"State reset failed during teardown (non-fatal): {exc}"
                )
        else:
            self.logger.warning(
                "Session not alive during teardown — skipping state reset "
                "(prevents cascading failures from a dead session)"
            )

        # --- Step 2: Quit driver ---
        self.driver_manager.quit_driver()
        elapsed = (datetime.now() - self._start_time).total_seconds()
        self.logger.info(f"TEST END: {self._test_name} (Duration: {elapsed:.2f}s)")

    # -------------------------------------------------------------------------
    # Test Data Helpers
    # -------------------------------------------------------------------------

    def get_user_data(self, user_type: str = "standard") -> Dict[str, str]:
        """Get user credentials from YAML test data.

        Args:
            user_type: Type of user (standard, locked, problem, etc.).

        Returns:
            Dict with 'username' and 'password' keys.
        """
        users = self.yaml_reader.get_users()
        for user in users:
            if user.get("type") == user_type:
                return {
                    "username": user.get("username", ""),
                    "password": user.get("password", ""),
                }
        return {"username": "", "password": ""}

    def get_invalid_user_data(self, index: int = 0) -> Dict[str, str]:
        """Get invalid user data from YAML.

        Args:
            index: Index of the invalid user data entry.

        Returns:
            Dict with invalid user credentials and expected error.
        """
        users = self.yaml_reader.get_invalid_users()
        if 0 <= index < len(users):
            return users[index]
        return {"username": "", "password": "", "expected_error": ""}

    def get_product_data(self, index: int = 0) -> Dict[str, Any]:
        """Get product data from YAML.

        Args:
            index: Index of the product.

        Returns:
            Dict with product information.
        """
        products = self.yaml_reader.get_products()
        if 0 <= index < len(products):
            return products[index]
        return {}

    def get_checkout_data(self, data_type: str = "valid", index: int = 0) -> Dict[str, Any]:
        """Get checkout test data.

        Args:
            data_type: 'valid' or 'invalid'.
            index: Index within the data type.

        Returns:
            Dict with checkout information.
        """
        checkout_info = self.yaml_reader.get_checkout_info()
        entries = checkout_info.get(data_type, [])
        if 0 <= index < len(entries):
            return entries[index]
        return {}

    # -------------------------------------------------------------------------
    # Navigation Helpers
    # -------------------------------------------------------------------------

    def launch_app(self) -> None:
        """Launch or relaunch the application."""
        if self.driver:
            try:
                app_package = self.config.get("app.package", "com.swaglabsmobileapp")
                app_activity = self.config.get("app.activity", ".MainActivity")
                # appium-python-client >= 4.x removed start_activity(); use
                # activate_app with a start_activity fallback for older clients.
                try:
                    self.driver.activate_app(app_package)
                except AttributeError:
                    self.driver.start_activity(app_package, app_activity)
                self.logger.info("App launched")
            except Exception as e:
                self.logger.error(f"Failed to launch app: {e}")
                raise

    def close_app(self) -> None:
        """Close the application."""
        if self.driver:
            try:
                self.driver.close_app()
                self.logger.info("App closed")
            except Exception as e:
                self.logger.error(f"Failed to close app: {e}")

    def terminate_app(self) -> None:
        """Terminate the application process."""
        if self.driver:
            try:
                app_package = self.config.get("app.package", "com.swaglabsmobileapp")
                self.driver.terminate_app(app_package)
                self.logger.info("App terminated")
            except Exception as e:
                self.logger.error(f"Failed to terminate app: {e}")
