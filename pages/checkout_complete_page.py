"""Checkout Complete Page object for the Sauce Labs Demo app.

Provides locators and methods for verifying the order completion
screen and navigating back to the products page.
"""

from typing import Optional

from appium.webdriver.common.appiumby import AppiumBy

from core.base_page import BasePage


class CheckoutCompletePage(BasePage):
    """Page object for the Checkout Complete screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    PAGE_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='CHECKOUT: COMPLETE!']")
    SUCCESS_IMAGE = (AppiumBy.XPATH, "//android.widget.ScrollView/android.view.ViewGroup/android.widget.ImageView")
    SUCCESS_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='THANK YOU FOR YOU ORDER']")
    SUCCESS_MESSAGE = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, 'Your order has been dispatched')]")
    BACK_HOME_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-BACK HOME")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized CheckoutCompletePage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def click_back_home_button(self) -> None:
        """Tap the Back Home button to return to products."""
        self._logger.info("Clicking Back Home button")
        self.click(self.BACK_HOME_BUTTON)

    def navigate_back_to_products(self) -> None:
        """Navigate back to the products page after order completion."""
        self._logger.info("Navigating back to products")
        self.click_back_home_button()

    # -------------------------------------------------------------------------
    # Getter Methods
    # -------------------------------------------------------------------------

    def get_success_title(self) -> str:
        """Get the success title text.

        Returns:
            Success title string.
        """
        try:
            return self.get_text(self.SUCCESS_TITLE)
        except Exception:
            return ""

    def get_success_message(self) -> str:
        """Get the success message text.

        Returns:
            Success message string.
        """
        try:
            return self.get_text(self.SUCCESS_MESSAGE)
        except Exception:
            return ""

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_complete_page_displayed(self) -> bool:
        """Check if the checkout complete page is displayed.

        Returns:
            True if complete page is shown.
        """
        return self.is_element_displayed(self.PAGE_TITLE, timeout=10)

    def is_success_title_displayed(self) -> bool:
        """Check if the success title is displayed.

        Returns:
            True if success title is shown.
        """
        return self.is_element_displayed(self.SUCCESS_TITLE)

    def is_success_message_displayed(self) -> bool:
        """Check if the success message is displayed.

        Returns:
            True if success message is shown.
        """
        return self.is_element_displayed(self.SUCCESS_MESSAGE)

    def is_back_home_button_displayed(self) -> bool:
        """Check if the Back Home button is displayed.

        Returns:
            True if Back Home button is shown.
        """
        return self.is_element_displayed(self.BACK_HOME_BUTTON)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_complete_page_displayed(self) -> None:
        """Assert that the checkout complete page is displayed."""
        self.assert_element_displayed(
            self.PAGE_TITLE,
            "Checkout complete page should be displayed",
        )
        self._logger.info("✓ Checkout complete page is displayed")

    def assert_order_successful(self) -> None:
        """Assert that the order was completed successfully."""
        self.assert_element_displayed(
            self.SUCCESS_TITLE,
            "Success title should be displayed",
        )
        self.assert_element_displayed(
            self.SUCCESS_MESSAGE,
            "Success message should be displayed",
        )
        self._logger.info("✓ Order completed successfully")

    def assert_success_title(self, expected_title: str) -> None:
        """Assert the success title text.

        Args:
            expected_title: Expected title text.
        """
        self.assert_text_equals(
            self.SUCCESS_TITLE,
            expected_title,
            f"Success title should be '{expected_title}'",
        )
        self._logger.info(f"✓ Success title is '{expected_title}'")

    def assert_success_message_contains(self, expected_text: str) -> None:
        """Assert the success message contains expected text.

        Args:
            expected_text: Text that should be in the message.
        """
        self.assert_text_contains(
            self.SUCCESS_MESSAGE,
            expected_text,
            f"Success message should contain '{expected_text}'",
        )

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the checkout complete page to load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.SUCCESS_TITLE, timeout)
        self._logger.debug("Checkout complete page loaded")
