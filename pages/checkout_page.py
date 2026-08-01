"""Checkout Page object for the Sauce Labs Demo app.

Provides locators and methods for interacting with the checkout
information screen including form filling and validation.
"""

from typing import Optional

from appium.webdriver.common.appiumby import AppiumBy

from core.base_page import BasePage


class CheckoutPage(BasePage):
    """Page object for the Checkout Information screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    PAGE_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='CHECKOUT: INFORMATION']")
    FIRST_NAME_FIELD = (AppiumBy.ACCESSIBILITY_ID, "test-First Name")
    LAST_NAME_FIELD = (AppiumBy.ACCESSIBILITY_ID, "test-Last Name")
    ZIP_CODE_FIELD = (AppiumBy.ACCESSIBILITY_ID, "test-Zip/Postal Code")
    CONTINUE_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-CONTINUE")
    CANCEL_BUTTON = (AppiumBy.XPATH, "//android.widget.TextView[@text='CANCEL']")
    ERROR_MESSAGE = (AppiumBy.XPATH, "//android.view.ViewGroup[@content-desc='test-Error message']//android.widget.TextView")
    ERROR_MESSAGE_CONTAINER = (AppiumBy.ACCESSIBILITY_ID, "test-Error message")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized CheckoutPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def enter_first_name(self, first_name: str) -> None:
        """Enter the first name.

        Args:
            first_name: First name text.
        """
        self._logger.info(f"Entering first name: '{first_name}'")
        self.send_keys(self.FIRST_NAME_FIELD, first_name)

    def enter_last_name(self, last_name: str) -> None:
        """Enter the last name.

        Args:
            last_name: Last name text.
        """
        self._logger.info(f"Entering last name: '{last_name}'")
        self.send_keys(self.LAST_NAME_FIELD, last_name)

    def enter_zip_code(self, zip_code: str) -> None:
        """Enter the zip/postal code.

        Args:
            zip_code: Zip code text.
        """
        self._logger.info(f"Entering zip code: '{zip_code}'")
        self.send_keys(self.ZIP_CODE_FIELD, zip_code)

    def click_continue_button(self) -> None:
        """Tap the Continue button."""
        self._logger.info("Clicking Continue button")
        self.click(self.CONTINUE_BUTTON)

    def click_cancel_button(self) -> None:
        """Tap the Cancel button."""
        self._logger.info("Clicking Cancel button")
        self.click(self.CANCEL_BUTTON)

    def fill_checkout_info(
        self, first_name: str, last_name: str, zip_code: str
    ) -> None:
        """Fill in the checkout information form.

        Args:
            first_name: First name.
            last_name: Last name.
            zip_code: Zip/Postal code.
        """
        self._logger.info(
            f"Filling checkout info: '{first_name} {last_name}', '{zip_code}'"
        )
        self.enter_first_name(first_name)
        self.enter_last_name(last_name)
        self.enter_zip_code(zip_code)

    def complete_checkout_info(
        self, first_name: str, last_name: str, zip_code: str
    ) -> None:
        """Fill checkout info and continue.

        Args:
            first_name: First name.
            last_name: Last name.
            zip_code: Zip/Postal code.
        """
        self.fill_checkout_info(first_name, last_name, zip_code)
        self.click_continue_button()

    def clear_all_fields(self) -> None:
        """Clear all input fields."""
        self._logger.info("Clearing all checkout fields")
        first_name_el = self.find_element(self.FIRST_NAME_FIELD)
        last_name_el = self.find_element(self.LAST_NAME_FIELD)
        zip_code_el = self.find_element(self.ZIP_CODE_FIELD)
        first_name_el.clear()
        last_name_el.clear()
        zip_code_el.clear()

    # -------------------------------------------------------------------------
    # Getter Methods
    # -------------------------------------------------------------------------

    def get_error_message(self) -> str:
        """Get the error message text if present.

        Returns:
            Error message text or empty string.
        """
        try:
            return self.get_text(self.ERROR_MESSAGE)
        except Exception:
            return ""

    def get_entered_first_name(self) -> str:
        """Get the currently entered first name."""
        return self.get_attribute(self.FIRST_NAME_FIELD, "text")

    def get_entered_last_name(self) -> str:
        """Get the currently entered last name."""
        return self.get_attribute(self.LAST_NAME_FIELD, "text")

    def get_entered_zip_code(self) -> str:
        """Get the currently entered zip code."""
        return self.get_attribute(self.ZIP_CODE_FIELD, "text")

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_checkout_page_displayed(self) -> bool:
        """Check if the checkout page is displayed.

        Returns:
            True if checkout page is shown.
        """
        return self.is_element_displayed(self.PAGE_TITLE, timeout=10)

    def is_error_message_displayed(self) -> bool:
        """Check if an error message is displayed.

        Returns:
            True if error shown.
        """
        return self.is_element_displayed(self.ERROR_MESSAGE_CONTAINER, timeout=3)

    def is_continue_button_enabled(self) -> bool:
        """Check if the Continue button is enabled.

        Returns:
            True if enabled.
        """
        return self.is_element_enabled(self.CONTINUE_BUTTON)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_checkout_page_displayed(self) -> None:
        """Assert that the checkout information page is displayed."""
        self.assert_element_displayed(
            self.PAGE_TITLE,
            "Checkout information page should be displayed",
        )
        self._logger.info("✓ Checkout information page is displayed")

    def assert_error_message(self, expected_error: str) -> None:
        """Assert the error message text.

        Args:
            expected_error: Expected error message.
        """
        actual = self.get_error_message()
        assert actual == expected_error, (
            f"Expected error '{expected_error}', but got '{actual}'"
        )
        self._logger.info(f"✓ Error message displayed: '{expected_error}'")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the checkout page to load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.PAGE_TITLE, timeout)
        self._logger.debug("Checkout page loaded")
