"""Checkout Overview Page object for the Sauce Labs Demo app.

Provides locators and methods for reviewing the order summary,
validating items, prices, and completing the purchase.
"""

from typing import Any, Dict, List, Optional

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.remote.webelement import WebElement

from core.base_page import BasePage


class CheckoutOverviewPage(BasePage):
    """Page object for the Checkout Overview screen."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    PAGE_TITLE = (AppiumBy.XPATH, "//android.widget.TextView[@text='CHECKOUT: OVERVIEW']")
    CART_ITEM = (AppiumBy.ACCESSIBILITY_ID, "test-Item")
    ITEM_NAME = (AppiumBy.ACCESSIBILITY_ID, "test-Item title")
    # FIX(2026-08-01): on SwagLabs v2.7.1 the overview rows reuse the cart
    # item composable — the NAME is the first TextView child of the
    # 'test-Description' group, there is NO 'test-Item title' node here
    # (same layout as the cart screen, verified via live dump).
    ITEM_NAME_XPATH = (
        AppiumBy.XPATH,
        "//android.view.ViewGroup[@content-desc='test-Description']"
        "/android.widget.TextView[1]",
    )
    ITEM_PRICE = (AppiumBy.ACCESSIBILITY_ID, "test-Price")
    ITEM_QUANTITY = (AppiumBy.ACCESSIBILITY_ID, "test-Quantity")
    TOTAL_LABEL = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, 'Total:')]")
    # FIX(2026-08-01): verified via full live page-source dump on the
    # connected device — the overview footer renders the total as a plain
    # TextView with text 'Total: $32.39' and NO content-desc.  The old
    # locator (@content-desc='test-Total') matched 0 elements, so
    # get_total_price() always returned '' and the total-price test failed.
    TOTAL_PRICE = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, 'Total:')]")
    TAX_LABEL = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, 'Tax:')]")
    ITEM_TOTAL_LABEL = (AppiumBy.XPATH, "//android.widget.TextView[contains(@text, 'Item total:')]")
    FINISH_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-FINISH")
    CANCEL_BUTTON = (AppiumBy.XPATH, "//android.widget.TextView[@text='CANCEL']")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized CheckoutOverviewPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def get_cart_items(self) -> List[WebElement]:
        """Get all items in the order summary.

        Returns:
            List of item WebElements.
        """
        return self.find_elements(self.CART_ITEM)

    def get_item_count(self) -> int:
        """Get the number of items in the overview (scroll-aware).

        The overview is a lazy ScrollView — below-fold rows are absent from
        the a11y hierarchy until scrolled (same root cause as the cart
        screen).  Count unique item names across scrolls.

        Returns:
            Number of items.
        """
        names = self.get_item_names()
        count = len(names)
        self._logger.info(f"Overview has {count} item(s)")
        return count

    def get_item_names(self) -> List[str]:
        """Get the names of items in the overview (viewport read).

        FIX(2026-08-01): verified on the live device that the overview page
        has NO ``test-Item title`` accessibility node (0 matches) — the
        rows reuse the cart composable, so the name is the first TextView
        child of the ``test-Description`` group.  Also verified that the
        overview renders ALL items in the initial viewport without any
        scrolling, and that a scroll gesture corrupts the lazy tree read on
        slow devices (Realme/ColorOS).  Strategy: settled viewport read
        first (deterministic), scroll-collect only as a fallback for long
        lists, then ``test-Item title`` for other app builds.

        Returns:
            List of item name strings.
        """
        names = self.scroll.collect_visible_texts(self.ITEM_NAME_XPATH)
        if not names:
            names = self.scroll.collect_unique_texts(self.ITEM_NAME_XPATH)
        if not names:
            names = self.scroll.collect_unique_texts(self.ITEM_NAME)
        return names

    def get_item_prices(self) -> List[str]:
        """Get the prices of items in the overview.

        Returns:
            List of price strings.
        """
        elements = self.find_elements(self.ITEM_PRICE)
        return [el.text for el in elements if el.text]

    def get_total_price(self) -> str:
        """Get the total price including tax.

        Returns:
            Total price string.
        """
        try:
            return self.get_text(self.TOTAL_PRICE)
        except Exception:
            return ""

    def get_total_label_text(self) -> str:
        """Get the total label text.

        Returns:
            Total label string.
        """
        try:
            return self.get_text(self.TOTAL_LABEL)
        except Exception:
            return ""

    def click_finish_button(self) -> None:
        """Tap the Finish button to complete the order.

        The overview screen is a scroll container and the Finish button can
        sit below the fold on real devices (verified on the Realme) — the
        lazy-rendered ScrollView does not expose it to the a11y hierarchy
        until scrolled. Scroll it into view first so the click never times
        out.
        """
        self._logger.info("Clicking Finish button")
        # Scroll until the button's centre is on-screen — the overview is a
        # lazy ScrollView and a partially-visible FINISH would otherwise be
        # tapped off-screen (silent miss).
        self.scroll.scroll_until_clickable_in_view(self.FINISH_BUTTON, max_swipes=6)
        self.click(self.FINISH_BUTTON)

    def click_cancel_button(self) -> None:
        """Tap the Cancel button."""
        self._logger.info("Clicking Cancel button")
        self.click(self.CANCEL_BUTTON)

    def complete_order(self) -> None:
        """Complete the order by clicking Finish."""
        self._logger.info("Completing order")
        self.click_finish_button()

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_overview_page_displayed(self) -> bool:
        """Check if the overview page is displayed.

        Returns:
            True if overview page is shown.
        """
        return self.is_element_displayed(self.PAGE_TITLE, timeout=10)

    def is_item_in_overview(self, product_name: str) -> bool:
        """Check if a product is in the order overview.

        Args:
            product_name: Product name to check.

        Returns:
            True if product is in overview.
        """
        names = self.get_item_names()
        return product_name in names

    def is_finish_button_displayed(self) -> bool:
        """Check if the Finish button is displayed.

        Returns:
            True if Finish button is shown.
        """
        return self.is_element_displayed(self.FINISH_BUTTON)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_overview_page_displayed(self) -> None:
        """Assert that the checkout overview page is displayed."""
        self.assert_element_displayed(
            self.PAGE_TITLE,
            "Checkout overview page should be displayed",
        )
        self._logger.info("✓ Checkout overview page is displayed")

    def assert_item_in_overview(self, product_name: str) -> None:
        """Assert that a product is in the overview.

        Args:
            product_name: Expected product name.
        """
        assert self.is_item_in_overview(product_name), (
            f"Item '{product_name}' should be in the overview"
        )
        self._logger.info(f"✓ Item '{product_name}' is in the overview")

    def assert_item_count(self, expected_count: int) -> None:
        """Assert the number of items in the overview.

        Args:
            expected_count: Expected number of items.
        """
        actual = self.get_item_count()
        assert actual == expected_count, (
            f"Expected {expected_count} item(s) in overview, found {actual}"
        )
        self._logger.info(f"✓ Overview has {expected_count} item(s)")

    def assert_total_label_contains(self, expected_text: str) -> None:
        """Assert the total label contains expected text.

        Args:
            expected_text: Text that should be in the total label.
        """
        label = self.get_total_label_text()
        assert expected_text in label, (
            f"Expected total to contain '{expected_text}', got '{label}'"
        )
        self._logger.info(f"✓ Total label contains '{expected_text}'")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_page_to_load(self, timeout: Optional[int] = None) -> None:
        """Wait for the overview page to load.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(self.PAGE_TITLE, timeout)
        self._logger.debug("Checkout overview page loaded")
