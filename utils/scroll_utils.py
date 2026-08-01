"""Scroll utility providing reusable scrolling methods.

Handles various scrolling strategies for mobile applications
including scroll into view, scroll to text, and scroll by direction.
"""

from typing import Any, Optional, Set, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
)
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait

from utils.logger import get_logger


class ScrollUtils:
    """Reusable scrolling methods for mobile applications."""

    def __init__(self, driver: Any):
        self._driver = driver
        self._logger = get_logger(__name__)

    def scroll_into_view(
        self, locator: Tuple[str, str], max_swipes: int = 5
    ) -> Optional[WebElement]:
        """Scroll to bring an element into view.

        Args:
            locator: Tuple of (By strategy, locator string).
            max_swipes: Maximum number of swipe attempts.

        Returns:
            The WebElement if found, None otherwise.
        """
        for attempt in range(max_swipes):
            try:
                element = self._driver.find_element(*locator)
                if element.is_displayed():
                    self._logger.debug(
                        f"Element found on scroll attempt {attempt + 1}: {locator}"
                    )
                    return element
            except NoSuchElementException:
                pass

            self._scroll_down()
            self._logger.debug(f"Scrolled down (attempt {attempt + 1}/{max_swipes})")

        self._logger.warning(f"Element not found after {max_swipes} scrolls: {locator}")
        return None

    def collect_visible_texts(
        self,
        locator: Tuple[str, str],
        retries: int = 3,
        settle_timeout: float = 2.0,
    ) -> list[str]:
        """Read texts from the current viewport without scrolling.

        On some screens (SwagLabs checkout overview) every item is already
        rendered in the initial viewport — verified live: all 3 item names
        present and stable across 3s with NO scroll gesture.  Swiping such
        a fully-visible list corrupts the read (Appium element references
        go stale during the lazy-tree rebuild and return unrelated text), so
        the safest strategy here is a settled read of the visible nodes
        only.

        Args:
            locator: Tuple of (By strategy, locator string) for the name node.
            retries: Number of settled re-reads when the first is empty
                (the page may still be composing rows after navigation).
            settle_timeout: Seconds to wait for the tree to settle per retry.

        Returns:
            Sorted list of unique element texts.
        """
        previous: Set[str] = set()
        for _ in range(retries):
            self._wait_tree_settled(locator, settle_timeout)
            current: Set[str] = set()
            self._read_into(locator, current)
            if current and current == previous:
                # Two consecutive settled reads agree — the viewport has
                # finished composing, so this set is trustworthy.
                return sorted(current)
            previous = current
        return sorted(previous)

    def collect_unique_texts(
        self, locator: Tuple[str, str], max_swipes: int = 8,
        settle_timeout: float = 2.0,
    ) -> list[str]:
        """Swipe through a lazy list collecting unique element texts.

        Lazy-rendered scroll containers (products grid, cart, checkout
        overview) only expose viewport items to the accessibility tree, so a
        plain ``find_elements`` undercounts.  This swipes down until no new
        texts appear, then restores the scroll position to the top.

        Each swipe is followed by an explicit settle wait: on slow devices
        (Realme/ColorOS) the accessibility tree is rebuilt asynchronously
        after a scroll gesture, and reading it mid-animation returns stale
        or mismatched nodes (verified live: one scroll turned three correct
        item names into a single unrelated description).  ``WebDriverWait``
        polls until two consecutive snapshots of the tree are identical, so
        reads always hit a stable tree — no ``time.sleep``.

        Args:
            locator: Tuple of (By strategy, locator string) for the name node.
            max_swipes: Maximum number of swipe attempts.
            settle_timeout: Seconds to wait for the tree to settle after a
                swipe gesture before reading it.

        Returns:
            Sorted list of unique element texts.
        """
        values: Set[str] = set()
        # Read the initial (top-of-list) viewport first — for short lists
        # (cart / overview with a few items) this is already complete and
        # no scrolling is required.
        self._wait_tree_settled(locator, settle_timeout)
        self._read_into(locator, values)

        down_swipes = 0
        for _ in range(max_swipes):
            before = set(values)
            self._scroll_down()
            down_swipes += 1
            self._wait_tree_settled(locator, settle_timeout)
            self._read_into(locator, values)
            if values == before:
                # Nothing new revealed — reached the end of the list.
                break

        # Restore the scroll position so callers see the list from the top.
        for _ in range(down_swipes):
            self._scroll_up()
        return sorted(values)

    def _read_into(self, locator: Tuple[str, str], values: Set[str]) -> None:
        """Read every visible element's text into ``values``.

        Tolerates stale elements: the lazy tree can rebuild between
        ``find_elements`` and the per-element ``.text`` round-trip, so a
        ``StaleElementReferenceException`` is caught and the element is
        skipped instead of failing the whole collection.

        Args:
            locator: Tuple of (By strategy, locator string).
            values: Set to accumulate unique non-empty texts into.
        """
        for element in self._driver.find_elements(*locator):
            try:
                text = (element.text or "").strip()
            except StaleElementReferenceException:
                # Tree rebuilt mid-read — skip this element.
                continue
            if text:
                values.add(text)

    def _wait_tree_settled(
        self, locator: Tuple[str, str], timeout: float = 2.0
    ) -> None:
        """Wait until the lazy accessibility tree stops changing.

        Polls the set of element texts until two consecutive snapshots are
        identical (the scroll animation has finished and the tree has been
        rebuilt).  Best-effort: if the tree never stabilises within
        ``timeout`` the read proceeds anyway rather than hanging the test.

        Args:
            locator: Tuple of (By strategy, locator string).
            timeout: Maximum seconds to wait for stability.
        """
        state: dict = {"last": None}

        def _stable(driver: Any) -> bool:
            signature = tuple(
                (el.text or "") for el in driver.find_elements(*locator)
            )
            if signature == state["last"]:
                return True
            state["last"] = signature
            return False
        try:
            WebDriverWait(
                self._driver, timeout, poll_frequency=0.2
            ).until(_stable)
        except Exception:
            self._logger.debug(
                f"Tree did not stabilise within {timeout}s for {locator} — "
                "proceeding with current snapshot"
            )

    def scroll_until_clickable_in_view(
        self,
        locator: Tuple[str, str],
        max_swipes: int = 8,
        settle_fraction: float = 0.85,
    ) -> Optional[WebElement]:
        """Scroll until the element's vertical centre is comfortably on-screen.

        Unlike :meth:`scroll_into_view` (which stops as soon as the node is
        attached to the accessibility tree), this keeps scrolling until the
        element's centre is inside the viewport — above ``settle_fraction``
        of the screen height.  Lazy-rendered containers (SwagLabs products
        grid / checkout overview) can report ``displayed=True`` for a node
        whose centre is still below the fold; tapping it then silently
        misses.  Direction-aware: scrolls down if the element is below the
        viewport and up if it is above (handles resumed sessions that left
        the list scrolled).

        Args:
            locator: Tuple of (By strategy, locator string).
            max_swipes: Maximum number of swipe attempts.
            settle_fraction: Centre Y must be < ``height * fraction``.

        Returns:
            The WebElement when fully in view, None otherwise.
        """
        size = self._driver.get_window_size()
        height = int(size.get("height", 1920))
        for attempt in range(max_swipes):
            try:
                element = self._driver.find_element(*locator)
                rect = element.rect
                center_y = int(rect.get("y", 0)) + int(rect.get("height", 0)) // 2
                if element.is_displayed() and 0 <= center_y <= height * settle_fraction:
                    self._logger.debug(
                        f"Element centred in view (attempt {attempt + 1}): {locator}"
                    )
                    return element
                if center_y < 0:
                    self._scroll_up()
                    self._logger.debug(
                        f"Element above viewport — scrolled up (attempt {attempt + 1})"
                    )
                    continue
            except NoSuchElementException:
                pass

            self._scroll_down()
            self._logger.debug(f"Scrolled down (attempt {attempt + 1}/{max_swipes})")

        self._logger.warning(
            f"Element not centred in view after {max_swipes} scrolls: {locator}"
        )
        return None

    def scroll_to_text(self, text: str, max_swipes: int = 5) -> Optional[WebElement]:
        """Scroll to an element containing specific text using UiAutomator2.

        Args:
            text: The text to search for.
            max_swipes: Maximum number of swipe attempts.

        Returns:
            The WebElement containing the text, or None.
        """
        locator = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            f'new UiScrollable(new UiSelector().scrollable(true).instance(0))'
            f'.scrollIntoView(new UiSelector().textContains("{text}").instance(0))',
        )

        try:
            element = self._driver.find_element(*locator)
            self._logger.debug(f"Scrolled to text: '{text}'")
            return element
        except Exception as e:
            self._logger.warning(f"Failed to scroll to text '{text}': {e}")
            return self.scroll_into_view(
                (AppiumBy.ANDROID_UIAUTOMATOR, f'textContains("{text}")'),
                max_swipes,
            )

    def _scroll_down(self) -> None:
        """Perform a scroll down gesture."""
        size = self._driver.get_window_size()
        width = size["width"]
        height = size["height"]

        start_x = width // 2
        start_y = int(height * 0.8)
        end_y = int(height * 0.2)

        self._driver.swipe(start_x, start_y, start_x, end_y, 800)

    def _scroll_up(self) -> None:
        """Perform a scroll up gesture."""
        size = self._driver.get_window_size()
        width = size["width"]
        height = size["height"]

        start_x = width // 2
        start_y = int(height * 0.2)
        end_y = int(height * 0.8)

        self._driver.swipe(start_x, start_y, start_x, end_y, 800)

    def scroll_down_to_element(
        self, locator: Tuple[str, str], max_swipes: int = 5
    ) -> Optional[WebElement]:
        """Scroll down until element is found or max attempts reached.

        Args:
            locator: Tuple of (By strategy, locator string).
            max_swipes: Maximum scroll attempts.

        Returns:
            The located element or None.
        """
        return self.scroll_into_view(locator, max_swipes)

    def scroll_up_to_element(
        self, locator: Tuple[str, str], max_swipes: int = 5
    ) -> Optional[WebElement]:
        """Scroll up until element is found or max attempts reached.

        Args:
            locator: Tuple of (By strategy, locator string).
            max_swipes: Maximum scroll attempts.

        Returns:
            The located element or None.
        """
        for attempt in range(max_swipes):
            try:
                element = self._driver.find_element(*locator)
                if element.is_displayed():
                    self._logger.debug(
                        f"Element found on scroll up attempt {attempt + 1}"
                    )
                    return element
            except NoSuchElementException:
                pass

            self._scroll_up()

        return None

    def scroll_to_element_in_list(
        self,
        list_locator: Tuple[str, str],
        item_text: str,
        max_swipes: int = 5,
    ) -> Optional[WebElement]:
        """Scroll within a specific list container to find an item by text.

        Args:
            list_locator: Locator for the scrollable list container.
            item_text: Text of the item to find.
            max_swipes: Maximum scroll attempts.

        Returns:
            The located item element or None.
        """
        scrollable = (
            AppiumBy.ANDROID_UIAUTOMATOR,
            f'new UiScrollable(new UiSelector().resourceId("{list_locator[1]}"))'
            f'.scrollIntoView(new UiSelector().textContains("{item_text}"))',
        )

        for _ in range(max_swipes):
            try:
                element = self._driver.find_element(*scrollable)
                self._logger.debug(f"Found '{item_text}' in list")
                return element
            except Exception:
                self._scroll_down()

        return None

    def scroll_to_bottom(self, steps: int = 10) -> None:
        """Scroll to the bottom of the page.

        Args:
            steps: Number of scroll gestures to perform.
        """
        for i in range(steps):
            self._scroll_down()
            self._logger.debug(f"Scroll to bottom: step {i + 1}/{steps}")

    def scroll_to_top(self, steps: int = 10) -> None:
        """Scroll to the top of the page.

        Args:
            steps: Number of scroll gestures to perform.
        """
        for i in range(steps):
            self._scroll_up()
            self._logger.debug(f"Scroll to top: step {i + 1}/{steps}")
