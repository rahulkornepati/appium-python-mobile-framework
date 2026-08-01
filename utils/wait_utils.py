"""Wait utility providing reusable explicit wait methods.

This module ensures no time.sleep() is ever used in the framework.
All waits use Appium's WebDriverWait with expected conditions.
"""

from typing import Any, Callable, Optional, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    StaleElementReferenceException,
)
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.wait import WebDriverWait

from utils.logger import get_logger


class WaitUtils:
    """Reusable explicit wait methods for Appium element interactions."""

    def __init__(self, driver: Any, timeout: int = 30, poll_frequency: float = 0.5):
        self._driver = driver
        self._timeout = timeout
        self._poll_frequency = poll_frequency
        self._logger = get_logger(__name__)

    @property
    def _wait(self) -> WebDriverWait:
        """Create a fresh WebDriverWait instance."""
        return WebDriverWait(
            driver=self._driver,
            timeout=self._timeout,
            poll_frequency=self._poll_frequency,
            ignored_exceptions=[
                NoSuchElementException,
                StaleElementReferenceException,
            ],
        )

    def wait_for_element_present(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> WebElement:
        """Wait until an element is present in the DOM.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            The located WebElement.

        Raises:
            TimeoutException: If element is not found within timeout.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            element = wait.until(ec.presence_of_element_located(locator))
            self._logger.debug(f"Element present: {locator}")
            return element
        except TimeoutException:
            self._logger.error(f"Element not present after {timeout or self._timeout}s: {locator}")
            raise

    def wait_for_element_visible(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> WebElement:
        """Wait until an element is visible (present and displayed).

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            The visible WebElement.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            element = wait.until(ec.visibility_of_element_located(locator))
            self._logger.debug(f"Element visible: {locator}")
            return element
        except TimeoutException:
            self._logger.error(f"Element not visible after {timeout or self._timeout}s: {locator}")
            raise

    def wait_for_element_clickable(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> WebElement:
        """Wait until an element is clickable.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            The clickable WebElement.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            element = wait.until(ec.element_to_be_clickable(locator))
            self._logger.debug(f"Element clickable: {locator}")
            return element
        except TimeoutException:
            self._logger.error(
                f"Element not clickable after {timeout or self._timeout}s: {locator}"
            )
            raise

    def wait_for_text_present(
        self, locator: Tuple[str, str], text: str, timeout: Optional[int] = None
    ) -> WebElement:
        """Wait until an element contains specific text.

        Args:
            locator: Tuple of (By strategy, locator string).
            text: Expected text content.
            timeout: Optional custom timeout.

        Returns:
            The located WebElement.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            element = wait.until(
                lambda driver: text in driver.find_element(*locator).text
            )
            self._logger.debug(f"Text '{text}' present in element: {locator}")
            return element
        except TimeoutException:
            self._logger.error(
                f"Text '{text}' not found in element after {timeout or self._timeout}s: {locator}"
            )
            raise

    def wait_for_element_to_disappear(
        self, locator: Tuple[str, str], timeout: Optional[int] = None
    ) -> bool:
        """Wait until an element is no longer present.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Optional custom timeout.

        Returns:
            True if element disappeared, False if timeout reached.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            result = wait.until(ec.invisibility_of_element_located(locator))
            self._logger.debug(f"Element disappeared: {locator}")
            return result
        except TimeoutException:
            self._logger.warning(
                f"Element did not disappear after {timeout or self._timeout}s: {locator}"
            )
            return False

    def wait_for_alert(self, timeout: Optional[int] = None) -> Any:
        """Wait for an alert to be present.

        Args:
            timeout: Optional custom timeout.

        Returns:
            The Alert object.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            alert = wait.until(ec.alert_is_present())
            self._logger.debug("Alert is present")
            return alert
        except TimeoutException:
            self._logger.error(f"No alert present after {timeout or self._timeout}s")
            raise

    def wait_for_condition(
        self,
        condition: Callable[[Any], Any],
        timeout: Optional[int] = None,
        error_message: str = "Condition not met",
    ) -> Any:
        """Wait for a custom condition.

        Args:
            condition: A callable that takes the driver and returns truthy value.
            timeout: Optional custom timeout.
            error_message: Error message if condition times out.

        Returns:
            The result of the condition callable.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )
        try:
            result = wait.until(condition)
            self._logger.debug(f"Custom condition met: {error_message}")
            return result
        except TimeoutException:
            self._logger.error(f"{error_message} after {timeout or self._timeout}s")
            raise

    def wait_for_any_present(
        self,
        locators: list[Tuple[str, str]],
        timeout: Optional[int] = None,
    ) -> Tuple[WebElement, Tuple[str, str]]:
        """Wait for any of the given locators to be present.

        Args:
            locators: List of locator tuples.
            timeout: Optional custom timeout.

        Returns:
            Tuple of (found_element, matching_locator).

        Raises:
            TimeoutException: If none of the elements are found.
        """
        wait = self._wait if timeout is None else WebDriverWait(
            self._driver, timeout, self._poll_frequency
        )

        def _find_any(driver: Any) -> Optional[Tuple[WebElement, Tuple[str, str]]]:
            for locator in locators:
                elements = driver.find_elements(*locator)
                if elements:
                    return elements[0], locator
            return None

        try:
            result = wait.until(lambda driver: _find_any(driver))
            self._logger.debug(f"Found element matching any of {len(locators)} locators")
            return result
        except TimeoutException:
            self._logger.error(
                f"None of {len(locators)} elements found after {timeout or self._timeout}s"
            )
            raise

    def is_element_present(self, locator: Tuple[str, str]) -> bool:
        """Check if an element is present without waiting.

        Args:
            locator: Tuple of (By strategy, locator string).

        Returns:
            True if element is present, False otherwise.
        """
        try:
            self._driver.find_element(*locator)
            return True
        except NoSuchElementException:
            return False

    def is_element_visible(self, locator: Tuple[str, str]) -> bool:
        """Check if an element is visible without waiting.

        Args:
            locator: Tuple of (By strategy, locator string).

        Returns:
            True if element is visible, False otherwise.
        """
        try:
            element = self._driver.find_element(*locator)
            return element.is_displayed()
        except NoSuchElementException:
            return False

    def update_timeout(self, timeout: int) -> None:
        """Update the default timeout value.

        Args:
            timeout: New timeout in seconds.
        """
        self._timeout = timeout
        self._logger.debug(f"Wait timeout updated to {timeout}s")
