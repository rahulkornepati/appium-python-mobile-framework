"""Navigation test cases for the Sauce Labs Demo app.

Tests app navigation patterns including back navigation,
menu navigation, and cross-screen navigation.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.menu_page import MenuPage
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from pages.checkout_complete_page import CheckoutCompletePage


@pytest.mark.navigation
@pytest.mark.regression
class TestNavigation(BaseTest):
    """Test class for Navigation functionality."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    def test_back_navigation_from_cart_to_products(self) -> None:
        """Test back navigation from cart to products.

        Steps:
        1. Navigate to cart
        2. Press back
        3. Verify products page
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act
        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()

        # Navigate back
        cart_page.go_back()

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Back navigation from cart to products")

    def test_back_navigation_from_checkout_to_cart(self) -> None:
        """Test back navigation from checkout to cart.

        Steps:
        1. Go to cart
        2. Proceed to checkout
        3. Press back
        4. Verify cart page
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()

        cart_page.click_checkout_button()
        checkout_page.assert_checkout_page_displayed()

        # Navigate back
        checkout_page.go_back()

        # Assert
        cart_page.assert_cart_page_displayed()
        self.logger.info("✓ Test PASSED: Back navigation from checkout to cart")

    def test_back_navigation_from_checkout_overview(self) -> None:
        """Test back navigation from checkout overview.

        Steps:
        1. Complete checkout info
        2. On overview page, press back
        3. Verify checkout info page
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        # Navigate back from overview
        checkout_page.go_back()

        # Assert - Should go back to checkout info
        checkout_page.assert_checkout_page_displayed()
        self.logger.info("✓ Test PASSED: Back navigation from overview")

    @pytest.mark.smoke
    def test_navigation_all_items_from_menu(self) -> None:
        """Test navigation to All Items from menu.

        Steps:
        1. Open menu and click All Items
        2. Verify products page
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        menu_page = MenuPage(self.driver)

        # Act
        menu_page.click_all_items()

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: All Items navigation from menu")

    def test_reset_app_state_via_menu(self) -> None:
        """Test Reset App State functionality.

        Steps:
        1. Add product to cart
        2. Reset app state from menu
        3. Verify cart is cleared
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        menu_page = MenuPage(self.driver)

        # Act - Add product
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.assert_cart_badge_count(1)

        # Reset app state
        menu_page.reset_app_state()

        # Assert
        assert products_page.get_cart_count() == 0, "Cart should be empty after reset"
        self.logger.info("✓ Test PASSED: Reset app state clears cart")

    def test_navigate_cart_from_multiple_screens(self) -> None:
        """Test cart navigation works from different screens.

        Steps:
        1. From products page, navigate to cart
        2. Go back to products
        3. Navigate to cart again
        4. Verify cart is accessible
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act - Navigate twice
        for i in range(2):
            products_page.click_cart_button()
            cart_page.assert_cart_page_displayed()
            # If first iteration, go back
            if i == 0:
                cart_page.go_back()
                products_page.assert_products_page_displayed()

        self.logger.info("✓ Test PASSED: Cart navigation works from products")
