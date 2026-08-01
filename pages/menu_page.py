"""Menu Page object for the navigation drawer.

Provides locators and methods for interacting with the side menu
including navigation, logout, and app state reset.
"""

from typing import Optional

from appium.webdriver.common.appiumby import AppiumBy

from core.base_page import BasePage


class MenuPage(BasePage):
    """Page object for the navigation drawer menu."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    MENU_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Menu")
    MENU_CONTAINER = (AppiumBy.XPATH, "//android.view.ViewGroup[@content-desc='test-Menu']/..")
    ALL_ITEMS_OPTION = (AppiumBy.XPATH, "//android.widget.TextView[@text='ALL ITEMS']")
    ABOUT_OPTION = (AppiumBy.XPATH, "//android.widget.TextView[@text='ABOUT']")
    LOGOUT_OPTION = (AppiumBy.XPATH, "//android.widget.TextView[@text='LOGOUT']")
    RESET_APP_STATE_OPTION = (AppiumBy.XPATH, "//android.widget.TextView[@text='RESET APP STATE']")
    CLOSE_MENU_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Close Menu")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized MenuPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def open_menu(self) -> None:
        """Open the navigation drawer menu."""
        self._logger.info("Opening navigation menu")
        self.click(self.MENU_BUTTON)

    def close_menu(self) -> None:
        """Close the navigation drawer menu."""
        self._logger.info("Closing navigation menu")
        try:
            self.click(self.CLOSE_MENU_BUTTON)
        except Exception:
            # Try tapping outside the menu
            self.go_back()

    def click_all_items(self) -> None:
        """Click on 'All Items' menu option."""
        self._logger.info("Clicking 'All Items'")
        self.open_menu()
        self.click(self.ALL_ITEMS_OPTION)

    def click_about(self) -> None:
        """Click on 'About' menu option."""
        self._logger.info("Clicking 'About'")
        self.open_menu()
        self.click(self.ABOUT_OPTION)

    def click_logout(self) -> None:
        """Click on 'Logout' menu option."""
        self._logger.info("Clicking 'Logout'")
        self.open_menu()
        self.click(self.LOGOUT_OPTION)

    def click_reset_app_state(self) -> None:
        """Click on 'Reset App State' menu option."""
        self._logger.info("Clicking 'Reset App State'")
        self.open_menu()
        self.click(self.RESET_APP_STATE_OPTION)

    def logout(self) -> None:
        """Complete logout flow via the menu."""
        self._logger.info("Performing logout")
        self.click_logout()

    def reset_app_state(self) -> None:
        """Reset the app state via the menu."""
        self._logger.info("Resetting app state")
        self.click_reset_app_state()
        self.close_menu()

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_menu_displayed(self) -> bool:
        """Check if the navigation menu is open.

        Returns:
            True if menu is displayed.
        """
        return self.is_element_displayed(self.LOGOUT_OPTION, timeout=3)

    def is_logout_option_displayed(self) -> bool:
        """Check if the logout option is visible in the menu.

        Returns:
            True if logout option is displayed.
        """
        return self.is_element_displayed(self.LOGOUT_OPTION, timeout=5)

    def is_reset_app_state_displayed(self) -> bool:
        """Check if the reset app state option is visible.

        Returns:
            True if reset option is displayed.
        """
        return self.is_element_displayed(self.RESET_APP_STATE_OPTION, timeout=3)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_menu_is_open(self) -> None:
        """Assert that the menu is open."""
        assert self.is_menu_displayed(), "Menu should be open"
        self._logger.info("✓ Menu is open")

    def assert_logout_successful(self) -> None:
        """Assert that logout was successful and login page is shown."""
        from pages.login_page import LoginPage

        login_page = LoginPage(self._driver)
        login_page.assert_login_page_displayed()
        self._logger.info("✓ Logout successful - Login page displayed")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_menu_to_open(self, timeout: Optional[int] = None) -> None:
        """Wait for the menu to open.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.LOGOUT_OPTION, timeout)
        self._logger.debug("Menu is open")

    def wait_for_menu_to_close(self, timeout: Optional[int] = None) -> None:
        """Wait for the menu to close.

        Args:
            timeout: Optional custom timeout.
        """
        success = self.wait.wait_for_element_to_disappear(
            self.LOGOUT_OPTION, timeout
        )
        if success:
            self._logger.debug("Menu closed")
