"""Complete order flow, device rotation, and network interruption test cases.

Tests the full end-to-end checkout flow, device rotation scenarios,
and network interruption handling for the Sauce Labs Demo app.
"""

import pytest
from selenium.common.exceptions import InvalidElementStateException

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from pages.checkout_overview_page import CheckoutOverviewPage
from pages.checkout_complete_page import CheckoutCompletePage


def _rotate(driver, orientation: str) -> bool:
    """Rotate the device, returning False when the device refuses it.

    FIX(2026-08-01): on some devices (e.g. OnePlus/Realme ColorOS) Appium's
    rotation to ROTATION_270 fails with ``InvalidElementStateException``
    ("Is it locked programmatically?") because the app or the launcher locks
    the orientation.  Rotation is a device/app capability — when it is
    unsupported the test must SKIP gracefully instead of failing the suite.

    Returns:
        True if the rotation succeeded, False if the device rejected it.
    """
    try:
        driver.orientation = orientation
        return True
    except InvalidElementStateException:
        return False


@pytest.mark.checkout
@pytest.mark.regression
class TestCompleteOrder(BaseTest):
    """Test class for Complete Order flow."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    @pytest.mark.sanity
    def test_complete_order_flow(self) -> None:
        """Test complete end-to-end order flow.

        Steps:
        1. Add product to cart
        2. Navigate to cart
        3. Proceed to checkout
        4. Enter checkout info
        5. Review order
        6. Complete order
        7. Verify success
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)
        complete_page = CheckoutCompletePage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        # Act - Complete order flow
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()

        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        overview_page.click_finish_button()

        # Assert
        complete_page.assert_complete_page_displayed()
        complete_page.assert_order_successful()
        self.logger.info("✓ Test PASSED: Complete order flow executed successfully")

    @pytest.mark.smoke
    def test_complete_order_with_multiple_products(self) -> None:
        """Test completing an order with multiple products.

        Steps:
        1. Add 3 products to cart
        2. Complete checkout
        3. Verify order success
        4. Verify correct items in overview
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)
        complete_page = CheckoutCompletePage(self.driver)

        checkout_data = self.get_checkout_data("valid", 1)
        products_to_add = [
            "Sauce Labs Backpack",
            "Sauce Labs Bike Light",
            "Sauce Labs Bolt T-Shirt",
        ]

        # Act
        for product in products_to_add:
            products_page.add_product_to_cart_by_name(product)

        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()
        cart_page.assert_cart_count(3)

        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        # Assert items in overview
        for product in products_to_add:
            overview_page.assert_item_in_overview(product)
        overview_page.assert_item_count(3)

        # Complete order
        overview_page.click_finish_button()
        complete_page.assert_complete_page_displayed()
        complete_page.assert_order_successful()
        self.logger.info("✓ Test PASSED: Order with multiple products completed")

    @pytest.mark.regression
    def test_order_overview_total_price_displayed(self) -> None:
        """Test that total price is displayed in order overview."""
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        overview_page.assert_overview_page_displayed()
        total = overview_page.get_total_price()
        assert total != "", "Total price should be displayed"
        assert "$" in total, "Total should contain dollar sign"
        self.logger.info(f"✓ Test PASSED: Total price '{total}' displayed")

    @pytest.mark.regression
    def test_return_to_products_after_order(self) -> None:
        """Test navigating back to products after completing order."""
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)
        complete_page = CheckoutCompletePage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        products_page.add_product_to_cart_by_name("Sauce Labs Onesie")
        products_page.click_cart_button()
        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )
        overview_page.click_finish_button()
        complete_page.assert_complete_page_displayed()

        complete_page.click_back_home_button()
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Returned to products after order")

    def test_order_with_empty_cart(self) -> None:
        """Test that empty cart checkout behavior is handled."""
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()
        assert cart_page.is_cart_empty(), "Cart should be empty"

        cart_page.click_checkout_button()
        checkout_page = CheckoutPage(self.driver)
        try:
            checkout_page.assert_checkout_page_displayed()
            checkout_page.click_cancel_button()
        except AssertionError:
            cart_page.assert_cart_page_displayed()

        self.logger.info("✓ Test PASSED: Empty cart checkout handled correctly")


@pytest.mark.regression
class TestDeviceRotation(BaseTest):
    """Test class for Device Rotation scenarios."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    def test_device_rotation_on_products_page(self) -> None:
        """Test device rotation on products page.

        Steps:
        1. Login and navigate to products
        2. Rotate device to landscape
        3. Verify products page is still displayed
        4. Rotate back to portrait
        5. Verify products page is still displayed

        Note: skipped when the device/app does not support rotation.
        """
        products_page = ProductsPage(self.driver)

        # Rotate to landscape (skip if the device locks rotation)
        if not _rotate(self.driver, "LANDSCAPE"):
            pytest.skip(
                "Device/app does not support rotation (ROTATION_270 rejected) "
                "— cannot validate rotation behaviour on this device"
            )
        self.logger.info("Device rotated to LANDSCAPE")
        products_page.assert_products_page_displayed()

        # Rotate back to portrait
        if not _rotate(self.driver, "PORTRAIT"):
            pytest.skip(
                "Device/app does not support rotation back to PORTRAIT"
            )
        self.logger.info("Device rotated to PORTRAIT")
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Device rotation on products page")

    def test_device_rotation_during_checkout(self) -> None:
        """Test device rotation during checkout process."""
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.click_checkout_button()
        checkout_page.assert_checkout_page_displayed()

        # Rotate to landscape (skip if the device locks rotation)
        if not _rotate(self.driver, "LANDSCAPE"):
            pytest.skip(
                "Device/app does not support rotation (ROTATION_270 rejected) "
                "— cannot validate rotation during checkout"
            )
        self.logger.info("Device rotated to LANDSCAPE during checkout")

        checkout_page.enter_first_name(checkout_data["first_name"])
        checkout_page.enter_last_name(checkout_data["last_name"])
        checkout_page.enter_zip_code(checkout_data["zip_code"])

        # Rotate back and continue
        if not _rotate(self.driver, "PORTRAIT"):
            pytest.skip(
                "Device/app does not support rotation back to PORTRAIT"
            )
        checkout_page.click_continue_button()
        overview_page.assert_overview_page_displayed()
        self.logger.info("✓ Test PASSED: Device rotation during checkout")


@pytest.mark.regression
class TestNetworkInterruption(BaseTest):
    """Test class for Network Interruption handling (simulated).

    Note: These tests simulate network interruptions by manipulating
    the device's network connectivity via ADB. In CI, these may need
    the emulator to support airplane mode toggling.
    """

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    def _toggle_airplane_mode(self, enable: bool) -> None:
        """Toggle airplane mode on the device via ADB.

        Args:
            enable: True to enable airplane mode, False to disable.
        """
        import subprocess

        state = "1" if enable else "0"
        try:
            subprocess.run(
                ["adb", "shell", "settings", "put", "global", "airplane_mode_on", state],
                capture_output=True,
                timeout=10,
            )
            subprocess.run(
                ["adb", "shell", "am", "broadcast", "-a", "android.intent.action.AIRPLANE_MODE"],
                capture_output=True,
                timeout=10,
            )
            self.logger.info(f"Airplane mode {'enabled' if enable else 'disabled'}")
        except Exception as e:
            self.logger.warning(f"Failed to toggle airplane mode: {e}")

    def test_product_page_loads_after_network_recovery(self) -> None:
        """Test that the product page still functions after network interruption.

        Steps:
        1. Enable airplane mode (simulate network loss)
        2. Interact with the products page
        3. Disable airplane mode
        4. Verify products page still works
        """
        products_page = ProductsPage(self.driver)
        products_page.assert_products_page_displayed()

        # Simulate network interruption
        self._toggle_airplane_mode(True)
        self.logger.info("Network interruption simulated (airplane mode ON)")

        # Try to interact with the page
        try:
            product_count = products_page.get_product_count()
            self.logger.info(f"Products still visible: {product_count}")
        except Exception as e:
            self.logger.warning(f"Products not accessible during network loss: {e}")

        # Restore network
        self._toggle_airplane_mode(False)
        self.logger.info("Network restored (airplane mode OFF)")

        # Verify app still works
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Product page functions after network recovery")

    def test_checkout_completes_after_network_restore(self) -> None:
        """Test completing checkout after network interruption.

        Steps:
        1. Add product to cart and go to checkout info
        2. Toggle airplane mode on/off
        3. Complete checkout
        4. Verify order completes
        """
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)
        complete_page = CheckoutCompletePage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        # Set up checkout
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.click_checkout_button()

        # Simulate network interruption before submitting
        self._toggle_airplane_mode(True)
        self.logger.info("Network interrupted during checkout")

        # Fill in details while offline (app should cache locally)
        checkout_page.enter_first_name(checkout_data["first_name"])
        checkout_page.enter_last_name(checkout_data["last_name"])
        checkout_page.enter_zip_code(checkout_data["zip_code"])

        # Restore network
        self._toggle_airplane_mode(False)
        self.logger.info("Network restored during checkout")

        # Complete checkout
        checkout_page.click_continue_button()
        overview_page.assert_overview_page_displayed()
        overview_page.click_finish_button()
        complete_page.assert_complete_page_displayed()
        complete_page.assert_order_successful()
        self.logger.info("✓ Test PASSED: Checkout completes after network restore")
