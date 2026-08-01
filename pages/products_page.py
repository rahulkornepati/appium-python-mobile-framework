"""Products Page object for the Sauce Labs Demo app.

Provides locators and methods for interacting with the product listing,
sorting, and individual product selection.
"""

from typing import Any, List, Optional, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.remote.webelement import WebElement

from core.base_page import BasePage


class ProductsPage(BasePage):
    """Page object for the Products listing screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    PAGE_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='PRODUCTS']")
    PRODUCT_CONTAINER = (AppiumBy.ACCESSIBILITY_ID, "test-Item")
    PRODUCT_IMAGE = (AppiumBy.ACCESSIBILITY_ID, "test-Image")
    PRODUCT_NAME = (AppiumBy.ACCESSIBILITY_ID, "test-Item title")
    PRODUCT_PRICE = (AppiumBy.ACCESSIBILITY_ID, "test-Price")
    ADD_TO_CART_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-ADD TO CART")
    REMOVE_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-REMOVE")
    # FIX(2026-08-01): old locator looked for a TextView with content-desc
    # 'test-Cart', but that content-desc lives on a ViewGroup (verified via
    # live uiautomator dump). The badge is the TextView descendant of the
    # 'test-Cart' ViewGroup (text='1' when one item is in the cart). The old
    # XPath never matched, so get_cart_count() always returned 0 even though
    # the badge visibly showed the count.
    CART_BADGE = (AppiumBy.XPATH, "//android.view.ViewGroup[@content-desc='test-Cart']//android.widget.TextView")
    CART_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Cart")
    SORT_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Modal Selector Button")
    SORT_NAME_ASC = (AppiumBy.XPATH, "//android.widget.TextView[@text='Name (A to Z)']")
    SORT_NAME_DESC = (AppiumBy.XPATH, "//android.widget.TextView[@text='Name (Z to A)']")
    SORT_PRICE_ASC = (AppiumBy.XPATH, "//android.widget.TextView[@text='Price (low to high)']")
    SORT_PRICE_DESC = (AppiumBy.XPATH, "//android.widget.TextView[@text='Price (high to low)']")
    PRODUCT_ROW = (AppiumBy.XPATH, "//android.view.ViewGroup[@content-desc='test-Item']")
    PRODUCT_NAME_TEXT = (AppiumBy.XPATH, ".//android.widget.TextView[@content-desc='test-Item title']")
    PRODUCT_PRICE_TEXT = (AppiumBy.XPATH, ".//android.widget.TextView[@content-desc='test-Price']")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized ProductsPage")

    # -------------------------------------------------------------------------
    # Product Interaction Methods
    # -------------------------------------------------------------------------

    def get_product_elements(self) -> List[WebElement]:
        """Get all product elements on the page.

        Returns:
            List of product container WebElements.
        """
        return self.find_elements(self.PRODUCT_CONTAINER)

    def get_product_count(self) -> int:
        """Get the number of products displayed (scroll-aware).

        The products grid is a lazy-rendered scroll container — only the
        items currently in the viewport exist in the accessibility
        hierarchy (e.g. 4 of 6 on the Realme). We swipe through the list
        collecting unique product names until no new items appear, then
        restore the scroll position.

        Returns:
            Total number of products.
        """
        names: set = set()
        previous = -1
        for _ in range(8):
            for element in self.find_elements(self.PRODUCT_NAME):
                text = element.text
                if text:
                    names.add(text)
            if len(names) == previous:
                break
            previous = len(names)
            self.swipe.swipe_up(0.5)
        self.swipe.swipe_down(0.8)  # restore scroll to top
        count = len(names)
        self._logger.info(f"Found {count} product(s)")
        return count

    def get_product_names(self) -> List[str]:
        """Get the names of all displayed products (scroll-aware).

        FIX(2026-08-01): the grid is lazy-rendered — only viewport items
        exist in the a11y tree (e.g. 4 of 6 on the Realme), so a plain
        ``find_elements`` undercounts and ``test_all_products_displayed``
        failed with "Expected 6 products, got 4".  Swipe through the list
        with settle waits, collecting unique names, then restore.

        Returns:
            List of product name strings.
        """
        return self.scroll.collect_unique_texts(self.PRODUCT_NAME)

    def get_product_prices(self) -> List[str]:
        """Get the prices of all displayed products (scroll-aware).

        FIX(2026-08-01): same lazy-grid fix as :meth:`get_product_names` —
        prices compose after titles on slow devices, so a single
        ``find_elements`` returned 2 prices for 4 names ("Names/prices count
        mismatch").  Scroll-collect with settle waits fixes the count.

        Returns:
            List of price strings.
        """
        return self.scroll.collect_unique_texts(self.PRODUCT_PRICE)

    def click_product_by_name(self, product_name: str) -> None:
        """Click on a product by its name to view details.

        Args:
            product_name: The name of the product to click.
        """
        self._logger.info(f"Clicking product: '{product_name}'")
        product_locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']",
        )
        self.click(product_locator)

    def add_product_to_cart_by_name(self, product_name: str) -> None:
        """Add a specific product to the cart (self-healing).

        After clicking ADD TO CART, verifies the tap actually registered by
        waiting for the row button to flip to REMOVE.  If the click landed
        during a page transition/animation and was swallowed, it retries
        once — this eliminates flaky empty-cart failures on real devices.

        Args:
            product_name: The name of the product to add.
        """
        self._logger.info(f"Adding product to cart: '{product_name}'")
        # Ensure the products page is fully settled before interacting
        # (avoids taps landing on stale coordinates right after login).
        self.wait_for_page_to_load()

        # FIX(2026-08-01): the grid is lazy-rendered — below-the-fold
        # products (e.g. 'Sauce Labs Bolt T-Shirt' in row 2 on the Realme)
        # are absent from the a11y hierarchy until scrolled into the
        # viewport. Scroll the row's ADD TO CART button itself until its
        # centre is on-screen (scrolling only to the title leaves the
        # button below the fold and the tap silently misses). Reset to the
        # top first so direction is deterministic even when a resumed
        # noReset session left the list scrolled.
        product_row_locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']/ancestor::android.view.ViewGroup[@content-desc='test-Item']"
            f"//android.widget.TextView[@text='ADD TO CART']",
        )

        self.swipe.swipe_down(0.9)  # idempotent reset toward the top
        self.scroll.scroll_until_clickable_in_view(product_row_locator, max_swipes=8)

        remove_locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']/ancestor::android.view.ViewGroup[@content-desc='test-Item']"
            f"//android.widget.TextView[@text='REMOVE']",
        )

        # FIX(2026-08-01): the first click used the default 30s clickable
        # wait — when the button is slow to become interactable after the
        # scroll (or a resumed noReset session left the list mid-render),
        # the test failed outright before the self-heal below could retry.
        # A bounded 10s timeout + immediate re-scroll/retry keeps the
        # self-heal effective (was failing tests 65/72 on the Realme).
        try:
            self.click(product_row_locator, timeout=10)
        except (TimeoutException, NoSuchElementException):
            self._logger.warning(
                f"First ADD TO CART click for '{product_name}' not interactable — retrying"
            )
            self.swipe.swipe_down(0.9)
            self.scroll.scroll_until_clickable_in_view(product_row_locator, max_swipes=8)
            try:
                self.click(product_row_locator, timeout=10)
            except (TimeoutException, NoSuchElementException):
                # Second click also failed — fall through to the REMOVE-confirm
                # self-heal below (it re-positions and retries once more with
                # the full wait), rather than propagating a bare timeout.
                self._logger.warning(
                    f"Retry ADD TO CART click for '{product_name}' also failed — "
                    "falling through to self-heal confirmation"
                )

        # Self-heal: confirm the button flipped to REMOVE; retry once if not.
        try:
            self.wait.wait_for_element_visible(remove_locator, timeout=5)
            self._logger.info(f"✓ '{product_name}' added to cart (confirmed via REMOVE state)")
            return
        except (TimeoutException, NoSuchElementException):
            pass

        # Only retry if the button is STILL showing ADD TO CART (i.e. the
        # first click genuinely did not register). If REMOVE is now visible,
        # the click actually succeeded — do not click again (avoids a
        # spurious failure / double-add when the REMOVE check was too slow).
        try:
            self.wait.wait_for_element_visible(remove_locator, timeout=2)
            self._logger.info(f"✓ '{product_name}' added to cart (confirmed on second check)")
            return
        except (TimeoutException, NoSuchElementException):
            pass

        self._logger.warning(
            f"ADD TO CART click for '{product_name}' not confirmed — retrying once"
        )
        # Re-position the button (state may have shifted) before retrying.
        self.swipe.swipe_down(0.9)
        self.scroll.scroll_until_clickable_in_view(product_row_locator, max_swipes=8)
        self.click(product_row_locator, timeout=10)
        self.wait.wait_for_element_visible(remove_locator, timeout=5)
        self._logger.info(f"✓ '{product_name}' added to cart on retry")

    def remove_product_from_cart_by_name(self, product_name: str) -> None:
        """Remove a specific product from the cart.

        Args:
            product_name: The name of the product to remove.
        """
        self._logger.info(f"Removing product from cart: '{product_name}'")
        product_row_locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']/ancestor::android.view.ViewGroup[@content-desc='test-Item']"
            f"//android.widget.TextView[@text='REMOVE']",
        )
        self.click(product_row_locator)

    def click_cart_button(self) -> None:
        """Tap the cart button to navigate to the cart."""
        self._logger.info("Clicking cart button")
        self.click(self.CART_BUTTON)

    def get_cart_count(self) -> int:
        """Get the number of items in the cart from the badge.

        Returns:
            Number of items in the cart (0 if badge not shown).
        """
        try:
            # Short timeout: when the cart is empty there is no badge node,
            # and waiting the default 30s on every empty-cart check would be
            # needlessly slow (it caused 33s runs in the last smoke report).
            text = self.get_text(self.CART_BADGE, timeout=2)
            return int(text.strip())
        except (TimeoutException, NoSuchElementException, ValueError):
            return 0

    # -------------------------------------------------------------------------
    # Sort Methods
    # -------------------------------------------------------------------------

    def click_sort_button(self) -> None:
        """Tap the sort button."""
        self._logger.info("Clicking sort button")
        self.click(self.SORT_BUTTON)

    def sort_by_name_ascending(self) -> None:
        """Sort products by Name (A to Z)."""
        self._logger.info("Sorting by Name (A to Z)")
        self.click_sort_button()
        self.click(self.SORT_NAME_ASC)

    def sort_by_name_descending(self) -> None:
        """Sort products by Name (Z to A)."""
        self._logger.info("Sorting by Name (Z to A)")
        self.click_sort_button()
        self.click(self.SORT_NAME_DESC)

    def sort_by_price_ascending(self) -> None:
        """Sort products by Price (low to high)."""
        self._logger.info("Sorting by Price (low to high)")
        self.click_sort_button()
        self.click(self.SORT_PRICE_ASC)

    def sort_by_price_descending(self) -> None:
        """Sort products by Price (high to low)."""
        self._logger.info("Sorting by Price (high to low)")
        self.click_sort_button()
        self.click(self.SORT_PRICE_DESC)

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_products_page_displayed(self, timeout: int = 10) -> bool:
        """Check if the products page is displayed.

        Args:
            timeout: Seconds to wait for the title (default 10).

        Returns:
            True if products page is shown, False otherwise.
        """
        return self.is_element_displayed(self.PAGE_TITLE, timeout=timeout)

    def is_product_displayed(self, product_name: str) -> bool:
        """Check if a specific product is displayed.

        Args:
            product_name: The product name to check.

        Returns:
            True if product is displayed.
        """
        locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']",
        )
        return self.is_element_displayed(locator, timeout=3)

    def is_add_to_cart_button_displayed(self) -> bool:
        """Check if the Add to Cart button is displayed on a product.

        Returns:
            True if button is displayed.
        """
        return self.is_element_displayed(self.ADD_TO_CART_BUTTON)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_products_page_displayed(self) -> None:
        """Assert that the products page is displayed."""
        self.assert_element_displayed(
            self.PAGE_TITLE,
            "Products page should be displayed",
        )
        self._logger.info("✓ Products page is displayed")

    def assert_product_count(self, expected_count: int) -> None:
        """Assert the number of products displayed.

        Args:
            expected_count: Expected number of products.
        """
        actual_count = self.get_product_count()
        assert actual_count == expected_count, (
            f"Expected {expected_count} products, but found {actual_count}"
        )
        self._logger.info(f"✓ Product count is {expected_count}")

    def assert_product_name_displayed(self, product_name: str) -> None:
        """Assert that a product name is displayed.

        Args:
            product_name: Expected product name.
        """
        assert self.is_product_displayed(product_name), (
            f"Product '{product_name}' should be displayed"
        )
        self._logger.info(f"✓ Product '{product_name}' is displayed")

    def assert_cart_badge_count(self, expected: int) -> None:
        """Assert the cart badge count matches expected.

        Args:
            expected: Expected cart count.
        """
        actual = self.get_cart_count()
        assert actual == expected, (
            f"Expected cart badge count {expected}, but got {actual}"
        )
        self._logger.info(f"✓ Cart badge count is {expected}")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the products page to load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.PAGE_TITLE, timeout)
        self._logger.debug("Products page loaded")
