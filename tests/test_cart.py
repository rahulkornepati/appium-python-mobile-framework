"""Cart test cases for the Sauce Labs Demo app.

Tests cart operations including adding, removing items, and cart validation.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.cart_page import CartPage


@pytest.mark.cart
@pytest.mark.regression
class TestCart(BaseTest):
    """Test class for Cart functionality."""

    def _after_setup(self) -> None:
        """Setup: Login and navigate to products."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    def test_add_single_product_to_cart_and_verify(self) -> None:
        """Test adding one product and verifying it's in the cart.

        Steps:
        1. Add Sauce Labs Backpack to cart
        2. Navigate to cart
        3. Verify item is in cart with correct name and price
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()

        # Assert
        cart_page.assert_cart_page_displayed()
        cart_page.assert_cart_count(1)
        cart_page.assert_item_in_cart("Sauce Labs Backpack")
        self.logger.info("✓ Test PASSED: Single product added and verified in cart")

    def test_add_and_remove_product_from_cart(self) -> None:
        """Test adding then removing a product from cart.

        Steps:
        1. Add Sauce Labs Backpack
        2. Navigate to cart
        3. Remove the item
        4. Verify cart is empty
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act - Add product
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()

        # Assert - Product is in cart
        cart_page.assert_item_in_cart("Sauce Labs Backpack")

        # Act - Remove product
        cart_page.remove_item_by_name("Sauce Labs Backpack")

        # Assert - Cart is empty
        assert cart_page.is_cart_empty(), "Cart should be empty after removing item"
        self.logger.info("✓ Test PASSED: Product added and removed from cart")

    @pytest.mark.smoke
    def test_cart_with_multiple_products(self) -> None:
        """Test adding multiple products to cart.

        Steps:
        1. Add Backpack and Bike Light
        2. Navigate to cart
        3. Verify 2 items in cart
        4. Verify correct product names
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.add_product_to_cart_by_name("Sauce Labs Bike Light")
        products_page.click_cart_button()

        # Assert
        cart_page.assert_cart_count(2)
        cart_page.assert_item_in_cart("Sauce Labs Backpack")
        cart_page.assert_item_in_cart("Sauce Labs Bike Light")
        self.logger.info("✓ Test PASSED: Multiple products in cart")

    def test_remove_one_product_from_multiple_in_cart(self) -> None:
        """Test removing one product when multiple items are in cart.

        Steps:
        1. Add Backpack and Bike Light
        2. Navigate to cart
        3. Remove Bike Light
        4. Verify only Backpack remains
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act - Add multiple products
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.add_product_to_cart_by_name("Sauce Labs Bike Light")
        products_page.click_cart_button()

        # Verify both are in cart
        cart_page.assert_cart_count(2)

        # Act - Remove one
        cart_page.remove_item_by_name("Sauce Labs Bike Light")

        # Assert
        cart_page.assert_cart_count(1)
        cart_page.assert_item_in_cart("Sauce Labs Backpack")
        cart_page.assert_item_not_in_cart("Sauce Labs Bike Light")
        self.logger.info("✓ Test PASSED: One product removed from multi-item cart")

    def test_continue_shopping_from_cart(self) -> None:
        """Test navigating back to products from cart.

        Steps:
        1. Add a product to cart
        2. Navigate to cart
        3. Click Continue Shopping
        4. Verify products page is displayed
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()
        cart_page.assert_cart_page_displayed()

        # Click Continue Shopping
        cart_page.click_continue_shopping_button()

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Continue shopping navigates back to products")

    @pytest.mark.regression
    def test_cart_persistence(self) -> None:
        """Test that cart items persist after navigating back and forth.

        Steps:
        1. Add a product to cart
        2. Navigate to cart
        3. Go back to products
        4. Navigate to cart again
        5. Verify item still exists
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act - Add and navigate
        products_page.add_product_to_cart_by_name("Sauce Labs Fleece Jacket")
        products_page.click_cart_button()
        cart_page.assert_item_in_cart("Sauce Labs Fleece Jacket")

        # Go back to products
        cart_page.click_continue_shopping_button()
        products_page.assert_products_page_displayed()

        # Navigate to cart again
        products_page.click_cart_button()

        # Assert
        cart_page.assert_item_in_cart("Sauce Labs Fleece Jacket")
        self.logger.info("✓ Test PASSED: Cart persistence verified")

    def test_remove_all_items_from_cart(self) -> None:
        """Test removing all items from the cart.

        Steps:
        1. Add multiple products to cart
        2. Navigate to cart
        3. Remove all items
        4. Verify cart is empty
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        cart_page = CartPage(self.driver)

        # Act - Add multiple products
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.add_product_to_cart_by_name("Sauce Labs Bike Light")
        products_page.add_product_to_cart_by_name("Sauce Labs Bolt T-Shirt")
        products_page.click_cart_button()

        # Remove all
        cart_page.remove_all_items()

        # Assert
        assert cart_page.is_cart_empty(), "Cart should be empty after removing all items"
        self.logger.info("✓ Test PASSED: All items removed from cart")
