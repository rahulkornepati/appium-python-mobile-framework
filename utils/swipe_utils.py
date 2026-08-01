"""Swipe utility providing reusable swipe gesture methods.

Handles various swipe directions and strategies for mobile applications.
"""

from enum import Enum
from typing import Any, Optional, Tuple

from utils.logger import get_logger


class SwipeDirection(Enum):
    """Enum representing swipe directions."""
    UP = "up"
    DOWN = "down"
    LEFT = "left"
    RIGHT = "right"


class SwipeUtils:
    """Reusable swipe methods for mobile applications."""

    def __init__(self, driver: Any):
        self._driver = driver
        self._logger = get_logger(__name__)

    def get_window_size(self) -> Tuple[int, int]:
        """Get the screen dimensions.

        Returns:
            Tuple of (width, height).
        """
        size = self._driver.get_window_size()
        return size["width"], size["height"]

    def swipe(
        self,
        start_x: int,
        start_y: int,
        end_x: int,
        end_y: int,
        duration: int = 800,
    ) -> None:
        """Perform a swipe gesture.

        Args:
            start_x: Starting X coordinate.
            start_y: Starting Y coordinate.
            end_x: Ending X coordinate.
            end_y: Ending Y coordinate.
            duration: Duration of swipe in milliseconds.
        """
        try:
            self._driver.swipe(start_x, start_y, end_x, end_y, duration)
            self._logger.debug(
                f"Swiped from ({start_x}, {start_y}) to ({end_x}, {end_y})"
            )
        except Exception as e:
            self._logger.error(f"Swipe failed: {e}")
            raise

    def swipe_up(self, distance_pct: float = 0.6) -> None:
        """Swipe up from middle of screen.

        Args:
            distance_pct: Percentage of screen height to swipe (0.0-1.0).
        """
        width, height = self.get_window_size()
        start_x = width // 2
        start_y = int(height * 0.7)
        end_y = int(height * (0.7 - distance_pct))

        self.swipe(start_x, start_y, start_x, max(end_y, 1))
        self._logger.debug("Swiped up")

    def swipe_down(self, distance_pct: float = 0.6) -> None:
        """Swipe down from middle of screen.

        Args:
            distance_pct: Percentage of screen height to swipe (0.0-1.0).
        """
        width, height = self.get_window_size()
        start_x = width // 2
        start_y = int(height * 0.3)
        end_y = int(height * (0.3 + distance_pct))

        self.swipe(start_x, start_y, start_x, min(end_y, height - 1))
        self._logger.debug("Swiped down")

    def swipe_left(self, distance_pct: float = 0.6) -> None:
        """Swipe left across the screen.

        Args:
            distance_pct: Percentage of screen width to swipe (0.0-1.0).
        """
        width, height = self.get_window_size()
        start_x = int(width * 0.7)
        end_x = int(width * (0.7 - distance_pct))
        start_y = height // 2

        self.swipe(start_x, start_y, max(end_x, 1), start_y)
        self._logger.debug("Swiped left")

    def swipe_right(self, distance_pct: float = 0.6) -> None:
        """Swipe right across the screen.

        Args:
            distance_pct: Percentage of screen width to swipe (0.0-1.0).
        """
        width, height = self.get_window_size()
        start_x = int(width * 0.3)
        end_x = int(width * (0.3 + distance_pct))
        start_y = height // 2

        self.swipe(start_x, start_y, min(end_x, width - 1), start_y)
        self._logger.debug("Swiped right")

    def swipe_element_left(
        self, element_mid_x: int, element_mid_y: int, distance_pct: float = 0.3
    ) -> None:
        """Swipe left on a specific element.

        Args:
            element_mid_x: X coordinate of element center.
            element_mid_y: Y coordinate of element center.
            distance_pct: Percentage of screen width to swipe.
        """
        width, _ = self.get_window_size()
        end_x = int(element_mid_x - (width * distance_pct))
        self.swipe(element_mid_x, element_mid_y, max(end_x, 1), element_mid_y)
        self._logger.debug("Swiped left on element")

    def swipe_element_right(
        self, element_mid_x: int, element_mid_y: int, distance_pct: float = 0.3
    ) -> None:
        """Swipe right on a specific element.

        Args:
            element_mid_x: X coordinate of element center.
            element_mid_y: Y coordinate of element center.
            distance_pct: Percentage of screen width to swipe.
        """
        width, _ = self.get_window_size()
        end_x = int(element_mid_x + (width * distance_pct))
        self.swipe(element_mid_x, element_mid_y, min(end_x, width - 1), element_mid_y)
        self._logger.debug("Swiped right on element")

    def swipe_direction(
        self, direction: SwipeDirection, distance_pct: float = 0.6
    ) -> None:
        """Swipe in a given direction.

        Args:
            direction: SwipeDirection enum value.
            distance_pct: Percentage of screen to swipe.
        """
        if direction == SwipeDirection.UP:
            self.swipe_up(distance_pct)
        elif direction == SwipeDirection.DOWN:
            self.swipe_down(distance_pct)
        elif direction == SwipeDirection.LEFT:
            self.swipe_left(distance_pct)
        elif direction == SwipeDirection.RIGHT:
            self.swipe_right(distance_pct)
