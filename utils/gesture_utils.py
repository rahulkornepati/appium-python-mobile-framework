"""Gesture utility providing reusable mobile gesture methods.

Handles common mobile gestures like tap, long press, pinch, zoom,
and other touch actions using W3C WebDriver Actions API.
"""

from typing import Any, Optional, Tuple

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.remote.webelement import WebElement

from utils.logger import get_logger


class GestureUtils:
    """Reusable gesture methods for mobile interactions."""

    def __init__(self, driver: Any):
        self._driver = driver
        self._logger = get_logger(__name__)

    def tap_element(self, element: WebElement) -> None:
        """Tap on a specific element.

        Args:
            element: The WebElement to tap.
        """
        try:
            element.click()
            self._logger.debug(f"Tapped element: {element}")
        except Exception as e:
            self._logger.error(f"Failed to tap element: {e}")
            raise

    def tap_coordinates(self, x: int, y: int) -> None:
        """Tap at specific screen coordinates.

        Args:
            x: X coordinate.
            y: Y coordinate.
        """
        try:
            ActionChains(self._driver).move_to_location(x, y).click().perform()
            self._logger.debug(f"Tapped at coordinates: ({x}, {y})")
        except Exception as e:
            self._logger.error(f"Failed to tap at coordinates ({x}, {y}): {e}")
            raise

    def double_tap(self, element: WebElement) -> None:
        """Double tap on a specific element.

        Args:
            element: The WebElement to double tap.
        """
        try:
            ActionChains(self._driver).move_to_element(element).click().click().perform()
            self._logger.debug(f"Double tapped element: {element}")
        except Exception as e:
            self._logger.error(f"Failed to double tap element: {e}")
            raise

    def long_press(self, element: WebElement, duration: int = 1000) -> None:
        """Long press on a specific element.

        Args:
            element: The WebElement to long press.
            duration: Press duration in milliseconds.
        """
        try:
            self._driver.execute_script(
                "mobile: longClickGesture",
                {
                    "elementId": element.id,
                    "duration": duration,
                },
            )
            self._logger.debug(f"Long pressed element for {duration}ms")
        except Exception as e:
            self._logger.error(f"Failed to long press element: {e}")
            raise

    def long_press_coordinates(self, x: int, y: int, duration: int = 1000) -> None:
        """Long press at specific screen coordinates.

        Args:
            x: X coordinate.
            y: Y coordinate.
            duration: Press duration in milliseconds.
        """
        try:
            self._driver.execute_script(
                "mobile: longClickGesture",
                {
                    "x": x,
                    "y": y,
                    "duration": duration,
                },
            )
            self._logger.debug(f"Long pressed at ({x}, {y}) for {duration}ms")
        except Exception as e:
            self._logger.error(f"Failed to long press at ({x}, {y}): {e}")
            raise

    def pinch(self, element: WebElement, scale: float = 0.5) -> None:
        """Pinch (zoom out) on an element.

        Args:
            element: The WebElement to pinch.
            scale: The scale factor (0.0 to 1.0).
        """
        try:
            self._driver.execute_script(
                "mobile: pinchOpenGesture",
                {
                    "elementId": element.id,
                    "scale": scale,
                },
            )
            self._logger.debug(f"Pinched element with scale: {scale}")
        except Exception as e:
            self._logger.error(f"Failed to pinch element: {e}")
            raise

    def zoom(self, element: WebElement, scale: float = 2.0) -> None:
        """Zoom (zoom in) on an element.

        Args:
            element: The WebElement to zoom.
            scale: The scale factor (greater than 1.0).
        """
        try:
            self._driver.execute_script(
                "mobile: pinchCloseGesture",
                {
                    "elementId": element.id,
                    "scale": scale,
                },
            )
            self._logger.debug(f"Zoomed element with scale: {scale}")
        except Exception as e:
            self._logger.error(f"Failed to zoom element: {e}")
            raise

    def drag_and_drop(
        self, source: WebElement, target: WebElement
    ) -> None:
        """Drag and drop from source element to target element.

        Args:
            source: The source WebElement.
            target: The target WebElement.
        """
        try:
            self._driver.execute_script(
                "mobile: dragGesture",
                {
                    "elementId": source.id,
                    "endX": target.location["x"] + target.size["width"] // 2,
                    "endY": target.location["y"] + target.size["height"] // 2,
                },
            )
            self._logger.debug("Drag and drop completed")
        except Exception as e:
            self._logger.error(f"Failed to drag and drop: {e}")
            raise

    def drag_and_drop_coordinates(
        self, start_x: int, start_y: int, end_x: int, end_y: int
    ) -> None:
        """Drag and drop from start coordinates to end coordinates.

        Args:
            start_x: Starting X coordinate.
            start_y: Starting Y coordinate.
            end_x: Ending X coordinate.
            end_y: Ending Y coordinate.
        """
        try:
            self._driver.execute_script(
                "mobile: dragGesture",
                {
                    "startX": start_x,
                    "startY": start_y,
                    "endX": end_x,
                    "endY": end_y,
                },
            )
            self._logger.debug(
                f"Drag from ({start_x}, {start_y}) to ({end_x}, {end_y})"
            )
        except Exception as e:
            self._logger.error(f"Failed to drag: {e}")
            raise
