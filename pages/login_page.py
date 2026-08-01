"""Login Page object for the Sauce Labs Demo app.

Provides locators and methods for interacting with the login screen
including authentication, error handling, and validation.
"""

from typing import Optional, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.remote.webelement import WebElement

from core.base_page import BasePage
from constants.app_constants import AppStrings, ErrorMessages


class LoginPage(BasePage):
    """Page object for the Login screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    USERNAME_FIELD = (AppiumBy.ACCESSIBILITY_ID, "test-Username")
    PASSWORD_FIELD = (AppiumBy.ACCESSIBILITY_ID, "test-Password")
    LOGIN_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-LOGIN")
    ERROR_MESSAGE = (AppiumBy.XPATH, "//android.view.ViewGroup[@content-desc='test-Error message']//android.widget.TextView")
    ERROR_MESSAGE_CONTAINER = (AppiumBy.ACCESSIBILITY_ID, "test-Error message")
    LOGIN_LOGO = (AppiumBy.XPATH, "//android.widget.ScrollView/android.view.ViewGroup/android.widget.ImageView[1]")
    USERNAME_FIELD_LABEL = (AppiumBy.ACCESSIBILITY_ID, "test-Username")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized LoginPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def enter_username(self, username: str) -> None:
        """Enter username into the username field.

        Args:
            username: The username to enter.
        """
        self._logger.info(f"Entering username: '{username}'")
        self.send_keys(self.USERNAME_FIELD, username)

    def enter_password(self, password: str) -> None:
        """Enter password into the password field.

        Args:
            password: The password to enter.
        """
        self._logger.info("Entering password")
        self.send_keys(self.PASSWORD_FIELD, password)

    def click_login_button(self) -> None:
        """Tap the Login button."""
        self._logger.info("Clicking Login button")
        self.click(self.LOGIN_BUTTON)

    def login(self, username: str, password: str) -> None:
        """Complete login flow with provided credentials (state-aware).

        Designed to work with ``noReset=true`` on devices where ``pm clear``
        is blocked (Realme/Oppo ColorOS).  When the app resumes already
        logged in (Products page), the method logs out via the menu first
        so the login form is reachable — otherwise it proceeds directly.
        This keeps every test working without modification in any order.

        Args:
            username: The username to enter.
            password: The password to enter.
        """
        self._logger.info(f"Logging in with username: '{username}'")

        # If the login form is NOT visible, we are on a stale screen
        # (usually Products after a resumed session). Log out to reach
        # the login form, then proceed with the actual login.
        # Use a short probe timeout (2s) so already-logged-in sessions
        # don't burn the default 5s per login call.
        if not self.is_username_field_displayed(timeout=2):
            self._logger.info(
                "Login form not visible — logging out first (noReset session)"
            )
            from pages.menu_page import MenuPage

            menu_page = MenuPage(self._driver)
            try:
                menu_page.click_logout()
            except Exception as exc:
                self._logger.warning(
                    f"Menu logout failed ({exc}) — relaunching app to login screen"
                )
                self._driver.terminate_app("com.swaglabsmobileapp")
                # NOTE: this appium-python-client version has no
                # start_activity(); activate_app() is the correct API.
                self._driver.activate_app("com.swaglabsmobileapp")

        self.enter_username(username)
        self.enter_password(password)
        self.click_login_button()

    def login_with_standard_user(self) -> None:
        """Login with standard_user credentials (reads from test data)."""
        from core.base_test import BaseTest
        bt = BaseTest()
        user = bt.get_user_data("standard")
        self.login(user.get("username", "standard_user"), user.get("password", "secret_sauce"))

    def login_with_locked_out_user(self) -> None:
        """Login with locked_out_user credentials (reads from test data)."""
        from core.base_test import BaseTest
        bt = BaseTest()
        user = bt.get_user_data("locked")
        if not user.get("username"):
            user = {"username": "locked_out_user", "password": "secret_sauce"}
        self.login(user.get("username", "locked_out_user"), user.get("password", "secret_sauce"))

    def login_with_problem_user(self) -> None:
        """Login with problem_user credentials (reads from test data)."""
        from core.base_test import BaseTest
        bt = BaseTest()
        user = bt.get_user_data("problem")
        if not user.get("username"):
            user = {"username": "problem_user", "password": "secret_sauce"}
        self.login(user.get("username", "problem_user"), user.get("password", "secret_sauce"))

    def login_with_performance_glitch_user(self) -> None:
        """Login with performance_glitch_user credentials (reads from test data)."""
        from core.base_test import BaseTest
        bt = BaseTest()
        user = bt.get_user_data("performance_glitch")
        if not user.get("username"):
            user = {"username": "performance_glitch_user", "password": "secret_sauce"}
        self.login(user.get("username", "performance_glitch_user"), user.get("password", "secret_sauce"))

    def clear_username_field(self) -> None:
        """Clear the username input field."""
        self._logger.info("Clearing username field")
        element = self.find_element(self.USERNAME_FIELD)
        element.clear()

    def clear_password_field(self) -> None:
        """Clear the password input field."""
        self._logger.info("Clearing password field")
        element = self.find_element(self.PASSWORD_FIELD)
        element.clear()

    # -------------------------------------------------------------------------
    # Getter Methods
    # -------------------------------------------------------------------------

    def get_error_message(self) -> str:
        """Get the error message text if present.

        Returns:
            The error message text, or empty string if not shown.
        """
        try:
            return self.get_text(self.ERROR_MESSAGE)
        except Exception:
            return ""

    def get_page_title_text(self) -> str:
        """Get the login page title.

        Returns:
            Title text from the login screen.
        """
        return self.get_page_title()

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_username_field_displayed(self, timeout: Optional[int] = 5) -> bool:
        """Check if the username field is displayed.

        Args:
            timeout: Seconds to wait for visibility (default 5).

        Returns:
            True if displayed, False otherwise.
        """
        return self.is_element_displayed(self.USERNAME_FIELD, timeout=timeout)

    def is_password_field_displayed(self) -> bool:
        """Check if the password field is displayed.

        Returns:
            True if displayed, False otherwise.
        """
        return self.is_element_displayed(self.PASSWORD_FIELD)

    def is_login_button_displayed(self) -> bool:
        """Check if the login button is displayed.

        Returns:
            True if displayed, False otherwise.
        """
        return self.is_element_displayed(self.LOGIN_BUTTON)

    def is_error_message_displayed(self) -> bool:
        """Check if an error message is displayed.

        Returns:
            True if error is shown, False otherwise.
        """
        return self.is_element_displayed(self.ERROR_MESSAGE_CONTAINER, timeout=3)

    def is_logged_in(self) -> bool:
        """Check if login was successful by verifying we navigated to products.

        Returns:
            True if logged in successfully, False otherwise.
        """
        from pages.products_page import ProductsPage

        products_page = ProductsPage(self._driver)
        return products_page.is_products_page_displayed()

    # -------------------------------------------------------------------------
    # Validation / Assertion Methods
    # -------------------------------------------------------------------------

    def assert_login_page_displayed(self) -> None:
        """Assert that the login page is displayed."""
        self.assert_element_displayed(
            self.USERNAME_FIELD,
            "Login page should be displayed with username field",
        )
        self.assert_element_displayed(
            self.PASSWORD_FIELD,
            "Login page should be displayed with password field",
        )
        self.assert_element_displayed(
            self.LOGIN_BUTTON,
            "Login page should be displayed with login button",
        )
        self._logger.info("✓ Login page is displayed with all elements")

    def assert_login_successful(self) -> None:
        """Assert that login was successful and products page is shown."""
        assert self.is_logged_in(), "Login should be successful and navigate to products page"
        self._logger.info("✓ Login successful - Products page displayed")

    def assert_error_message(self, expected_error: str) -> None:
        """Assert that the error message matches the expected error.

        Args:
            expected_error: The expected error message text.
        """
        actual_error = self.get_error_message()
        assert actual_error == expected_error, (
            f"Expected error '{expected_error}', but got '{actual_error}'"
        )
        self._logger.info(f"✓ Error message correctly displayed: '{expected_error}'")

    def assert_error_message_displayed(self) -> None:
        """Assert that the login error message container is displayed.

        FIX(2026-08-01): ``test_error_message_disappears_after_retry`` and
        ``test_locked_out_user_gets_proper_error`` referenced this method
        but it did not exist (AttributeError) — only ``is_error_message_displayed``
        and ``assert_error_message`` were available.
        """
        assert self.is_error_message_displayed(), (
            "Login error message should be displayed"
        )
        self._logger.info("✓ Login error message is displayed")

    def assert_login_failed(self) -> None:
        """Assert that login failed with an error message."""
        assert self.is_error_message_displayed(), "Login should have failed with error message"
        self._logger.info("✓ Login failed as expected with error message")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_login_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the login page to fully load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.USERNAME_FIELD, timeout)
        self._logger.debug("Login page loaded")
