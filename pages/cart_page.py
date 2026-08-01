"""Cart Page object for the Sauce Labs Demo app.

Provides locators and methods for interacting with the shopping cart
including viewing items, removing items, and proceeding to checkout.
"""

from typing import List, Optional

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
)
from selenium.webdriver.remote.webelement import WebElement

from core.base_page import BasePage


class CartPage(BasePage):
    """Page object for the Shopping Cart screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    PAGE_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='YOUR CART']")
    # FIX(2026-08-01): the cart header shows the authoritative item count in
    # a badge TextView inside the 'test-Cart' ViewGroup (verified live: with 3
    # items the badge reads '3' while the lazy ScrollView only renders 2 rows
    # in the a11y tree).  Reading this badge is deterministic and avoids the
    # scroll-based collection that corrupts the lazy tree on slow devices.
    CART_BADGE = (
        AppiumBy.XPATH,
        "//android.view.ViewGroup[@content-desc='test-Cart']//android.widget.TextView",
    )
    CART_ITEM = (AppiumBy.ACCESSIBILITY_ID, "test-Item")
    # On the CART screen the item NAME is a plain TextView (first child) inside
    # the 'test-Description' group — there is NO 'test-Item title' node here
    # (that accessibility id only exists on the Products page). Verified via
    # uiautomator dump on the SwagLabs v2.x build family (v2.7.1/Realme).
    CART_ITEM_NAME = (
        AppiumBy.XPATH,
        "//android.view.ViewGroup[@content-desc='test-Description']"
        "/android.widget.TextView[1]",
    )
    CART_ITEM_PRICE = (AppiumBy.ACCESSIBILITY_ID, "test-Price")
    # The price VALUE lives on a child TextView of the 'test-Price' group.
    CART_ITEM_PRICE_TEXT = (
        AppiumBy.XPATH,
        "//android.view.ViewGroup[@content-desc='test-Price']"
        "/android.widget.TextView",
    )
    CART_ITEM_DESCRIPTION = (AppiumBy.ACCESSIBILITY_ID, "test-Description")
    CART_ITEM_QUANTITY = (AppiumBy.ACCESSIBILITY_ID, "test-Amount")
    REMOVE_BUTTON = (AppiumBy.XPATH, "//android.widget.TextView[@text='REMOVE']")
    CHECKOUT_BUTTON = (AppiumBy.XPATH, "//android.widget.TextView[@text='CHECKOUT']")
    CONTINUE_SHOPPING_BUTTON = (AppiumBy.XPATH, "//android.widget.TextView[@text='CONTINUE SHOPPING']")
    EMPTY_CART_MESSAGE = (AppiumBy.XPATH, "//android.widget.TextView[@text='No items in your cart']")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized CartPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def get_cart_items(self) -> List[WebElement]:
        """Get all cart item elements.

        Returns:
            List of cart item WebElements.
        """
        return self.find_elements(self.CART_ITEM)

    def get_cart_item_count(self) -> int:
        """Get the number of items in the cart.

        FIX(2026-08-01): the cart header badge (``test-Cart`` -> badge
        TextView) is the authoritative item count and is deterministic — the
        lazy ScrollView only renders viewport rows in the a11y tree and a
        scroll gesture corrupts it on slow devices (verified live: badge '3'
        while only 2 rows present; repeated scroll-collect returned ``[]``).
        Fall back to name collection only when the badge is absent (empty
        cart).

        Returns:
            Number of items.
        """
        badge = self._get_badge_count()
        if badge is not None:
            self._logger.info(f"Cart has {badge} item(s) (header badge)")
            return badge
        names = self.get_cart_item_names()
        count = len(names)
        self._logger.info(f"Cart has {count} item(s)")
        return count

    def get_cart_item_names(self) -> List[str]:
        """Get the names of all items in the cart (scroll-aware).

        Reads the settled, currently-visible rows WITHOUT scrolling first —
        scrolling a short list corrupts the lazy tree on slow devices
        (verified live: a second call returned ``[]``).  Only when the
        visible read is empty or clearly below the badge count (a longer
        cart that genuinely needs a scroll) does it fall back to the
        scroll-based collection.

        Returns:
            List of item name strings.
        """
        badge = self._get_badge_count()
        names = self.scroll.collect_visible_texts(self.CART_ITEM_NAME)
        if not names or (badge is not None and len(names) < badge):
            names = self.scroll.collect_unique_texts(self.CART_ITEM_NAME)
        return names

    def _get_badge_count(self) -> Optional[int]:
        """Read the header cart badge count.

        Returns:
            The badge integer, or None when no badge is shown (empty cart).
        """
        try:
            text = self.get_text(self.CART_BADGE, timeout=2)
            return int(text.strip())
        except (TimeoutException, NoSuchElementException, ValueError):
            return None

    def get_cart_item_prices(self) -> List[str]:
        """Get the prices of all items in the cart.

        Returns:
            List of price strings.
        """
        elements = self.find_elements(self.CART_ITEM_PRICE_TEXT)
        return [el.text for el in elements if el.text]

    def remove_item_by_name(self, product_name: str) -> None:
        """Remove an item from the cart by its name.

        Args:
            product_name: Name of the product to remove.
        """
        self._logger.info(f"Removing '{product_name}' from cart")
        remove_locator = (
            AppiumBy.XPATH,
            f"//android.widget.TextView[@text='{product_name}']"
            f"/ancestor::android.view.ViewGroup[@content-desc='test-Item']"
            f"//android.widget.TextView[@text='REMOVE']",
        )
        self.click(remove_locator)

    def remove_item_by_index(self, index: int) -> None:
        """Remove an item from the cart by its index.

        Args:
            index: Index of the item to remove (0-based).
        """
        self._logger.info(f"Removing cart item at index {index}")
        items = self.get_cart_items()
        if 0 <= index < len(items):
            remove_button = items[index].find_element(*self.REMOVE_BUTTON)
            remove_button.click()
        else:
            raise IndexError(f"Cart item index {index} out of range")

    def click_checkout_button(self) -> None:
        """Tap the Checkout button.

        With several items in the cart the button sits below the fold in the
        lazy ScrollView and is absent from the a11y hierarchy until scrolled
        (verified live: 30s click timeout).  Scroll it into view first.
        """
        self._logger.info("Clicking Checkout button")
        self.scroll.scroll_until_clickable_in_view(self.CHECKOUT_BUTTON, max_swipes=6)
        self.click(self.CHECKOUT_BUTTON)

    def click_continue_shopping_button(self) -> None:
        """Tap the Continue Shopping button.

        Same below-the-fold lazy-render consideration as Checkout.
        """
        self._logger.info("Clicking Continue Shopping")
        self.scroll.scroll_until_clickable_in_view(
            self.CONTINUE_SHOPPING_BUTTON, max_swipes=6
        )
        self.click(self.CONTINUE_SHOPPING_BUTTON)

    def remove_all_items(self) -> None:
        """Remove all items from the cart."""
        self._logger.info("Removing all items from cart")
        while self.get_cart_item_count() > 0:
            remove_buttons = self.find_elements(self.REMOVE_BUTTON)
            if remove_buttons:
                remove_buttons[0].click()
                self._logger.debug("Removed one item")

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_cart_page_displayed(self) -> bool:
        """Check if the cart page is displayed.

        Returns:
            True if cart page is shown, False otherwise.
        """
        return self.is_element_displayed(self.PAGE_TITLE, timeout=10)

    def is_item_in_cart(self, product_name: str) -> bool:
        """Check if a specific product is in the cart.

        Args:
            product_name: Product name to check.

        Returns:
            True if product is in cart.
        """
        names = self.get_cart_item_names()
        return product_name in names

    def is_cart_empty(self) -> bool:
        """Check if the cart is empty.

        Returns:
            True if no items in cart.
        """
        return self.get_cart_item_count() == 0

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_cart_page_displayed(self) -> None:
        """Assert that the cart page is displayed."""
        self.assert_element_displayed(
            self.PAGE_TITLE,
            "Cart page should be displayed",
        )
        self._logger.info("✓ Cart page is displayed")

    def assert_item_in_cart(self, product_name: str) -> None:
        """Assert that a specific item is in the cart.

        Args:
            product_name: Expected product name.
        """
        assert self.is_item_in_cart(product_name), (
            f"Item '{product_name}' should be in the cart"
        )
        self._logger.info(f"✓ Item '{product_name}' is in the cart")

    def assert_item_not_in_cart(self, product_name: str) -> None:
        """Assert that a specific item is NOT in the cart.

        Args:
            product_name: Product that should not be in cart.
        """
        assert not self.is_item_in_cart(product_name), (
            f"Item '{product_name}' should NOT be in the cart"
        )
        self._logger.info(f"✓ Item '{product_name}' is not in the cart")

    def assert_cart_count(self, expected_count: int) -> None:
        """Assert the number of items in the cart.

        Args:
            expected_count: Expected number of items.
        """
        actual = self.get_cart_item_count()
        assert actual == expected_count, (
            f"Expected {expected_count} item(s) in cart, but found {actual}"
        )
        self._logger.info(f"✓ Cart has {expected_count} item(s)")

    def assert_cart_item_names(self, expected_names: List[str]) -> None:
        """Assert the names of items in the cart.

        Args:
            expected_names: List of expected product names.
        """
        actual_names = self.get_cart_item_names()
        assert actual_names == expected_names, (
            f"Expected cart items {expected_names}, but got {actual_names}"
        )
        self._logger.info(f"✓ Cart contains items: {expected_names}")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the cart page to load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.PAGE_TITLE, timeout)
        self._logger.debug("Cart page loaded")
