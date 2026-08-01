"""Tap utility providing reusable tap-based interaction methods.

Specialized tap methods for mobile interactions including
multi-tap, precise coordinate tapping, and element-based tapping.
"""

from typing import Any, Optional, Tuple

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.remote.webelement import WebElement

from utils.logger import get_logger


class TapUtils:
    """Reusable tap methods for mobile interactions."""

    def __init__(self, driver: Any):
        self._driver = driver
        self._logger = get_logger(__name__)

    def tap(self, element: WebElement) -> None:
        """Tap on an element.

        Args:
            element: The WebElement to tap.
        """
        try:
            element.click()
            self._logger.debug(f"Tapped element via click(): {element}")
        except Exception as e:
            self._logger.error(f"Failed to tap element: {e}")
            raise

    def tap_via_coordinates(self, element: WebElement) -> None:
        """Tap on an element using its center coordinates.

        Args:
            element: The WebElement whose center to tap.
        """
        try:
            location = element.location
            size = element.size
            x = location["x"] + size["width"] // 2
            y = location["y"] + size["height"] // 2

            ActionChains(self._driver).move_to_location(x, y).click().perform()
            self._logger.debug(f"Tapped at coordinates ({x}, {y})")
        except Exception as e:
            self._logger.error(f"Failed to tap via coordinates: {e}")
            raise

    def tap_multiple(self, elements: list[WebElement]) -> None:
        """Tap on multiple elements sequentially.

        Args:
            elements: List of WebElements to tap.
        """
        for i, element in enumerate(elements):
            try:
                self.tap(element)
                self._logger.debug(f"Multi-tap element {i + 1}/{len(elements)}")
            except Exception as e:
                self._logger.error(f"Failed on multi-tap element {i + 1}: {e}")
                raise

    def tap_with_offset(
        self, element: WebElement, x_offset: int, y_offset: int
    ) -> None:
        """Tap on an element with a relative offset from its center.

        Args:
            element: The reference WebElement.
            x_offset: Horizontal offset from element center.
            y_offset: Vertical offset from element center.
        """
        try:
            location = element.location
            size = element.size
            x = location["x"] + size["width"] // 2 + x_offset
            y = location["y"] + size["height"] // 2 + y_offset

            ActionChains(self._driver).move_to_location(x, y).click().perform()
            self._logger.debug(f"Tapped at offset ({x}, {y}) from element center")
        except Exception as e:
            self._logger.error(f"Failed to tap with offset: {e}")
            raise

    def tap_if_present(self, locator: Tuple[str, str]) -> bool:
        """Tap on an element if it is present.

        Args:
            locator: Tuple of (By strategy, locator string).

        Returns:
            True if tapped, False if element not present.
        """
        try:
            element = self._driver.find_element(*locator)
            element.click()
            self._logger.debug(f"Tapped element if present: {locator}")
            return True
        except Exception:
            return False

    def force_tap(self, element: WebElement) -> None:
        """Force tap using JavaScript executor.

        Args:
            element: The WebElement to force tap.
        """
        try:
            self._driver.execute_script("arguments[0].click();", element)
            self._logger.debug("Force tapped element via JavaScript")
        except Exception as e:
            self._logger.error(f"Failed to force tap: {e}")
            raise
