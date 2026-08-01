"""Product-related test cases for the Sauce Labs Demo app.

Tests product listing, product details, and product search functionality.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.search_page import SearchPage


@pytest.mark.product
@pytest.mark.regression
class TestProducts(BaseTest):
    """Test class for Product functionality."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user before each test."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    def test_products_page_displayed(self) -> None:
        """Test products page is displayed after login.

        Steps:
        1. Login with standard user
        2. Verify products page title
        3. Verify products are listed
        """
        # Arrange
        products_page = ProductsPage(self.driver)

        # Assert
        products_page.assert_products_page_displayed()
        products_page.assert_product_count(6)
        self.logger.info("✓ Test PASSED: Products page displayed with 6 products")

    @pytest.mark.regression
    def test_all_products_displayed(self) -> None:
        """Test all 6 products are displayed.

        Steps:
        1. Navigate to products page
        2. Verify all product names are present
        3. Verify all product prices are displayed
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        expected_products = [
            "Sauce Labs Backpack",
            "Sauce Labs Bike Light",
            "Sauce Labs Bolt T-Shirt",
            "Sauce Labs Fleece Jacket",
            "Sauce Labs Onesie",
            "Test.allTheThings() T-Shirt (Red)",
        ]

        # Act
        product_names = products_page.get_product_names()
        product_prices = products_page.get_product_prices()

        # Assert
        assert len(product_names) == 6, f"Expected 6 products, got {len(product_names)}"
        # FIX(2026-08-01): two products share the same price ($15.99 —
        # 'Sauce Labs Bolt T-Shirt' and 'Test.allTheThings() T-Shirt (Red)'
        # per resources/yaml/products.yaml), so the scroll-based unique
        # collection legitimately returns 5 prices for 6 products. Assert the
        # expected price SET is fully covered instead of a raw count of 6.
        expected_prices = {
            p.get("price") for p in self.yaml_reader.get_products()
            if p.get("price")
        }
        assert set(product_prices) == expected_prices, (
            f"Expected prices {sorted(expected_prices)}, "
            f"got {sorted(set(product_prices))}"
        )
        for expected in expected_products:
            assert expected in product_names, f"Missing product: {expected}"
        self.logger.info("✓ Test PASSED: All 6 products displayed correctly")

    def test_product_names_and_prices_visible(self) -> None:
        """Test that all product names and prices are visible.

        Steps:
        1. Check all product names are displayed
        2. Check all prices are displayed
        3. Verify price format
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        product_names = products_page.get_product_names()
        product_prices = products_page.get_product_prices()

        # Assert
        assert len(product_names) > 0, "No product names found"
        assert len(product_prices) > 0, "No product prices found"
        # FIX(2026-08-01): two products share $15.99, so unique price
        # collection returns 5 prices for 6 names — strict count equality is
        # invalid for this app's data. Verify all 6 names are listed and every
        # collected price is well-formed instead.
        assert len(product_names) == 6, (
            f"Expected 6 product names, got {len(product_names)}"
        )
        for price in product_prices:
            assert price.startswith("$"), f"Price doesn't start with $: {price}"
        self.logger.info("✓ Test PASSED: Product names and prices visible")

    @pytest.mark.regression
    def test_search_product_found(self) -> None:
        """Test searching for a product that exists.

        Steps:
        1. Open search
        2. Search for 'Backpack'
        3. Verify results contain 'Sauce Labs Backpack'
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("Backpack")

        # Assert
        search_page.assert_search_results_contain("Sauce Labs Backpack")
        self.logger.info("✓ Test PASSED: Product search found results")

    def test_search_product_not_found(self) -> None:
        """Test searching for a product that doesn't exist.

        Steps:
        1. Open search
        2. Search for 'NonexistentProduct'
        3. Verify no results message
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("NonexistentProduct12345")

        # Assert
        search_page.assert_no_results()
        self.logger.info("✓ Test PASSED: Search correctly shows no results")

    @pytest.mark.regression
    def test_clear_search(self) -> None:
        """Test clearing the search field.

        Steps:
        1. Open search and enter a query
        2. Clear search
        3. Verify search field is empty
        """
        # Arrange
        search_page = SearchPage(self.driver)
        search_page.search_for_product("Backpack")
        search_page.assert_search_results_contain("Sauce Labs Backpack")

        # Act
        search_page.clear_search()

        # Assert
        assert not search_page.is_no_results_message_displayed(), "Search should be cleared"
        self.logger.info("✓ Test PASSED: Search cleared successfully")

    @pytest.mark.smoke
    def test_add_single_product_to_cart(self) -> None:
        """Test adding a single product to the cart.

        Steps:
        1. Find a product
        2. Click Add to Cart
        3. Verify cart badge shows 1
        """
        # Arrange
        products_page = ProductsPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")

        # Assert
        products_page.assert_cart_badge_count(1)
        self.logger.info("✓ Test PASSED: Single product added to cart")

    @pytest.mark.smoke
    def test_remove_single_product_from_cart(self) -> None:
        """Test removing a product from the cart.

        Steps:
        1. Add a product to cart
        2. Remove the product
        3. Verify cart badge is gone
        """
        # Arrange
        products_page = ProductsPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.assert_cart_badge_count(1)

        # Remove the product
        products_page.remove_product_from_cart_by_name("Sauce Labs Backpack")

        # Assert
        cart_count = products_page.get_cart_count()
        assert cart_count == 0, f"Cart should be empty, but has {cart_count}"
        self.logger.info("✓ Test PASSED: Product removed from cart")

    @pytest.mark.regression
    def test_add_multiple_products_to_cart(self) -> None:
        """Test adding multiple products to the cart.

        Steps:
        1. Add Backpack
        2. Add Bike Light
        3. Verify cart badge shows 2
        """
        # Arrange
        products_page = ProductsPage(self.driver)

        # Act
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.add_product_to_cart_by_name("Sauce Labs Bike Light")

        # Assert
        products_page.assert_cart_badge_count(2)
        self.logger.info("✓ Test PASSED: Multiple products added to cart")
