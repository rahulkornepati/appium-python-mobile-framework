"""Base Page class that all page objects should inherit from.

Implements common functionality including element interactions,
wait strategies, logging, and exception handling. Follows the
Page Object Model design pattern.

Enhanced with:
  - LocatorManager: automatic multi-strategy fallback when element lookup fails.
  - ScreenshotManager: enterprise screenshot capture with HTML attachment.
"""

import re
from typing import Any, Dict, List, Optional, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.remote.webelement import WebElement

from utils.logger import get_logger
from utils.wait_utils import WaitUtils
from utils.scroll_utils import ScrollUtils
from utils.swipe_utils import SwipeUtils
from utils.tap_utils import TapUtils
from utils.gesture_utils import GestureUtils
from utils.screenshot_utils import ScreenshotUtils


class BasePage:
    """Base class for all page objects.

    Provides common element interaction methods, wait strategies,
    and logging for derived page classes.
    """

    def __init__(self, driver: Any):
        self._driver = driver
        self._logger = get_logger(self.__class__.__name__)

        # Initialize utilities
        self.wait = WaitUtils(driver)
        self.scroll = ScrollUtils(driver)
        self.swipe = SwipeUtils(driver)
        self.tap = TapUtils(driver)
        self.gesture = GestureUtils(driver)
        self.screenshot = ScreenshotUtils()

        # LocatorManager for automatic fallback on element lookup
        self._locator_manager: Any = None
        self._screenshot_manager: Any = None

    # -------------------------------------------------------------------------
    # Element Interaction Methods
    # -------------------------------------------------------------------------

    def find_element(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> WebElement:
        """Find an element with explicit wait and automatic locator fallback.

        If the primary locator fails, LocatorManager automatically retries
        with Accessibility ID → Resource ID → UiSelector → XPath.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            The located WebElement.
        """
        try:
            return self.wait.wait_for_element_visible(locator, timeout)
        except (TimeoutException, NoSuchElementException):
            # Try LocatorManager fallback
            lm = self._get_locator_manager()
            try:
                return lm.find_element(
                    primary_locator=locator,
                    fallback_data=self._build_fallback_data(locator),
                    element_name=locator[1][:40],
                    timeout=timeout or self.wait._timeout,
                )
            except NoSuchElementException:
                self._logger.error(f"Element not found with any strategy: {locator}")
                raise TimeoutException(f"Element not found after all fallbacks: {locator}")

    def find_elements(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> List[WebElement]:
        """Find multiple elements with explicit wait and fallback.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            List of WebElements.
        """
        # Primary lookup
        try:
            self.wait.wait_for_element_present(locator, timeout)
            elements = self._driver.find_elements(*locator)
            if elements:
                self._logger.debug(
                    f"Found {len(elements)} element(s) with locator: {locator}"
                )
                return elements
        except TimeoutException:
            pass

        # Fallback via LocatorManager
        try:
            lm = self._get_locator_manager()
            return lm.find_elements(
                primary_locator=locator,
                fallback_data=self._build_fallback_data(locator),
                element_name=locator[1][:40],
            )
        except (NoSuchElementException, TimeoutException):
            return []

    def click(self, locator: Tuple[str, str], timeout: Optional[int] = None) -> None:
        """Click on an element after waiting for it to be clickable.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.
        """
        try:
            element = self.wait.wait_for_element_clickable(locator, timeout)
            element.click()
            self._logger.info(f"Clicked element: {locator}")
        except Exception as e:
            self._logger.error(f"Failed to click element {locator}: {e}")
            self.screenshot.capture_screenshot(
                self._driver, f"CLICK_FAILURE_{self.__class__.__name__}"
            )
            raise

    def send_keys(
        self,
        locator: Tuple[str, str],
        text: str,
        clear_first: bool = True,
        timeout: Optional[int] = None,
    ) -> None:
        """Type text into an input field.

        Args:
            locator: Tuple of (By strategy, locator string).
            text: The text to type.
            clear_first: Whether to clear the field first.
            timeout: Optional custom timeout.
        """
        try:
            element = self.wait.wait_for_element_visible(locator, timeout)
            if clear_first:
                element.clear()
            element.send_keys(text)
            self._logger.info(
                f"Sent keys '{text}' to element: {locator}"
            )
        except Exception as e:
            self._logger.error(
                f"Failed to send keys to element {locator}: {e}"
            )
            self.screenshot.capture_screenshot(
                self._driver, f"SENDKEYS_FAILURE_{self.__class__.__name__}"
            )
            raise

    def get_text(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> str:
        """Get the visible text of an element.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            The element's text content.
        """
        try:
            element = self.wait.wait_for_element_visible(locator, timeout)
            text = element.text
            self._logger.debug(f"Got text '{text}' from element: {locator}")
            return text
        except Exception as e:
            self._logger.error(f"Failed to get text from element {locator}: {e}")
            raise

    def get_attribute(
        self,
        locator: Tuple[str, str],
        attribute: str,
        timeout: Optional[int] = None,
    ) -> str:
        """Get an attribute value from an element.

        Args:
            locator: Tuple of (By strategy, locator string).
            attribute: The attribute name.
            timeout: Optional custom timeout.

        Returns:
            The attribute value.
        """
        try:
            element = self.wait.wait_for_element_visible(locator, timeout)
            value = element.get_attribute(attribute)
            self._logger.debug(
                f"Got attribute '{attribute}' = '{value}' from element: {locator}"
            )
            return value or ""
        except Exception as e:
            self._logger.error(
                f"Failed to get attribute '{attribute}' from element {locator}: {e}"
            )
            raise

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_element_displayed(
        self, locator: Tuple[str, str], timeout: int = 5
    ) -> bool:
        """Check if an element is displayed, with automatic fallback.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Time to wait for visibility.

        Returns:
            True if displayed, False otherwise.
        """
        try:
            self.find_element(locator, timeout=timeout)
            return True
        except (TimeoutException, NoSuchElementException):
            return False

    def is_element_enabled(
        self, locator: Tuple[str, str], timeout: int = 5
    ) -> bool:
        """Check if an element is enabled, with automatic fallback.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Time to wait for visibility.

        Returns:
            True if enabled, False otherwise.
        """
        try:
            element = self.find_element(locator, timeout=timeout)
            return element.is_enabled()
        except (TimeoutException, NoSuchElementException):
            return False

    def wait_for_element_to_disappear(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> bool:
        """Wait for an element to disappear from the DOM.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            True if the element disappeared, False otherwise.
        """
        return self.wait.wait_for_element_to_disappear(locator, timeout)

    # -------------------------------------------------------------------------
    # Assertion Helpers
    # -------------------------------------------------------------------------

    def assert_element_displayed(
        self, locator: Tuple[str, str], message: Optional[str] = None
    ) -> None:
        """Assert that an element is displayed.

        Args:
            locator: Tuple of (By strategy, locator string).
            message: Optional custom error message.

        Raises:
            AssertionError: If the element is not displayed.
        """
        assert self.is_element_displayed(locator), message or (
            f"Element {locator} is not displayed"
        )
        self._logger.info(f"Assertion passed: element {locator} is displayed")

    def assert_text_equals(
        self,
        locator: Tuple[str, str],
        expected_text: str,
        message: Optional[str] = None,
    ) -> None:
        """Assert that an element's text matches the expected value.

        Args:
            locator: Tuple of (By strategy, locator string).
            expected_text: The expected text.
            message: Optional custom error message.
        """
        actual_text = self.get_text(locator)
        assert actual_text == expected_text, message or (
            f"Expected text '{expected_text}', but got '{actual_text}'"
        )
        self._logger.info(
            f"Assertion passed: text equals '{expected_text}'"
        )

    def assert_text_contains(
        self,
        locator: Tuple[str, str],
        expected_text: str,
        message: Optional[str] = None,
    ) -> None:
        """Assert that an element's text contains the expected text.

        Args:
            locator: Tuple of (By strategy, locator string).
            expected_text: The expected text substring.
            message: Optional custom error message.
        """
        actual_text = self.get_text(locator)
        assert expected_text in actual_text, message or (
            f"Expected text to contain '{expected_text}', "
            f"but got '{actual_text}'"
        )
        self._logger.info(
            f"Assertion passed: text contains '{expected_text}'"
        )

    def assert_element_enabled(
        self, locator: Tuple[str, str], message: Optional[str] = None
    ) -> None:
        """Assert that an element is enabled.

        Args:
            locator: Tuple of (By strategy, locator string).
            message: Optional custom error message.
        """
        assert self.is_element_enabled(locator), message or (
            f"Element {locator} is not enabled"
        )
        self._logger.info(f"Assertion passed: element {locator} is enabled")

    def assert_element_not_displayed(
        self, locator: Tuple[str, str], message: Optional[str] = None
    ) -> None:
        """Assert that an element is NOT displayed.

        Args:
            locator: Tuple of (By strategy, locator string).
            message: Optional custom error message.
        """
        assert not self.is_element_displayed(locator), message or (
            f"Element {locator} is unexpectedly displayed"
        )
        self._logger.info(
            f"Assertion passed: element {locator} is not displayed"
        )

    # -------------------------------------------------------------------------
    # Navigation and Utility Methods
    # -------------------------------------------------------------------------

    # ------------------------------------------------------------------
    # LocatorManager integration
    # ------------------------------------------------------------------

    def _get_locator_manager(self) -> Any:
        """Lazy-initialize and return the LocatorManager instance."""
        if self._locator_manager is None:
            from core.locator_manager import LocatorManager
            self._locator_manager = LocatorManager(self._driver)
        return self._locator_manager

    def _get_screenshot_manager(self) -> Any:
        """Lazy-initialize and return the ScreenshotManager instance."""
        if self._screenshot_manager is None:
            from core.screenshot_manager import ScreenshotManager
            self._screenshot_manager = ScreenshotManager()
        return self._screenshot_manager

    def _build_fallback_data(self, locator: Tuple[str, str]) -> Dict[str, str]:
        """Build fallback data from a primary locator.

        Extracts potential accessibility ID, text, or resource ID values
        from the locator's value string for use by LocatorManager's fallback.

        Args:
            locator: The primary (By, value) locator tuple.

        Returns:
            Dict with extracted fallback values.
        """
        by, value = locator
        data: Dict[str, str] = {}

        # If it's an accessibility ID, use it directly
        if by in (AppiumBy.ACCESSIBILITY_ID, "accessibility id"):
            data["accessibility_id"] = value
            # Remove 'test-' prefix for alternative XPath matching
            if value.startswith("test-"):
                data["text"] = value[5:]
            else:
                data["text"] = value

        # If it's a resource ID, use it directly
        elif by == AppiumBy.ID:
            data["resource_id"] = value
            # Extract the last segment as text hint
            if "/" in value:
                data["text"] = value.split("/")[-1]

        # If it's XPath, try to extract text
        elif by == AppiumBy.XPATH:
            text_match = re.search(r"@text='([^']+)'", value)
            if text_match:
                data["text"] = text_match.group(1)
            desc_match = re.search(r"@content-desc='([^']+)'", value)
            if desc_match:
                data["accessibility_id"] = desc_match.group(1)

        return data

    def get_page_title(self) -> str:
        """Get the title/header text of the current page.

        Subclasses should override this with their specific locator.
        """
        return ""

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the page to fully load.

        Subclasses should implement specific page load waits.
        """
        pass

    def take_screenshot(self, name: str = "screenshot") -> Optional[str]:
        """Capture a screenshot of the current page using ScreenshotManager.

        Args:
            name: Base name for the screenshot file.

        Returns:
            Filepath of the screenshot, or None.
        """
        sm = self._get_screenshot_manager()
        path = sm.capture(self._driver, name)
        if path:
            return str(path)
        return self.screenshot.capture_screenshot(self._driver, name)

    def refresh_page(self) -> None:
        """Refresh the current page context."""
        try:
            app_package = self._driver.capabilities.get("appium:appPackage", "")
            # appium-python-client >= 4.x removed start_activity(); use
            # activate_app with a start_activity fallback for older clients.
            try:
                self._driver.activate_app(app_package)
            except AttributeError:
                current_activity = self._driver.current_activity
                self._driver.start_activity(app_package, current_activity)
            self._logger.info("Page refreshed")
        except Exception as e:
            self._logger.error(f"Failed to refresh page: {e}")
            raise

    def go_back(self) -> None:
        """Press the Android back button."""
        try:
            self._driver.back()
            self._logger.info("Navigated back")
        except Exception as e:
            self._logger.error(f"Failed to go back: {e}")
            raise

    def hide_keyboard(self) -> None:
        """Hide the soft keyboard if it is displayed."""
        try:
            self._driver.hide_keyboard()
            self._logger.debug("Keyboard hidden")
        except Exception:
            self._logger.debug("Keyboard not visible or could not be hidden")
