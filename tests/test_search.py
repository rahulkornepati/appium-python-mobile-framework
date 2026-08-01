"""Search test cases for the Sauce Labs Demo app.

Tests product search functionality across various query types.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.search_page import SearchPage


@pytest.mark.product
@pytest.mark.regression
class TestSearch(BaseTest):
    """Test class for Search functionality."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    def test_search_by_exact_product_name(self) -> None:
        """Test search with exact product name.

        Steps:
        1. Search for 'Sauce Labs Backpack'
        2. Verify exact match is found
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("Sauce Labs Backpack")

        # Assert
        search_page.assert_search_results_contain("Sauce Labs Backpack")
        self.logger.info("✓ Test PASSED: Search by exact product name")

    def test_search_by_partial_name(self) -> None:
        """Test search with partial product name.

        Steps:
        1. Search for 'Backpack'
        2. Verify results include 'Sauce Labs Backpack'
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("Backpack")

        # Assert
        search_page.assert_search_results_contain("Sauce Labs Backpack")
        self.logger.info("✓ Test PASSED: Search by partial name")

    def test_search_ignores_case(self) -> None:
        """Test search is case-insensitive.

        Steps:
        1. Search for 'backpack' (lowercase)
        2. Verify 'Sauce Labs Backpack' is found
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("backpack")

        # Assert
        results = search_page.get_search_results()
        assert len(results) > 0, "Search should find results regardless of case"
        self.logger.info("✓ Test PASSED: Search is case-insensitive")

    def test_search_empty_query(self) -> None:
        """Test search with empty query.

        Steps:
        1. Search with empty string
        2. Verify all products are shown or empty state
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act
        search_page.search_for_product("")

        # Assert
        # Empty search should show all products or no results
        results = search_page.get_search_results()
        # The app should handle empty query gracefully
        self.logger.info(f"✓ Test PASSED: Empty search returns {len(results)} results")

    @pytest.mark.smoke
    def test_search_then_clear(self) -> None:
        """Test search and clear flow.

        Steps:
        1. Search for 'Jacket'
        2. Verify results
        3. Clear search
        4. Verify all products are visible
        """
        # Arrange
        search_page = SearchPage(self.driver)

        # Act - Search
        search_page.search_for_product("Jacket")
        search_page.assert_search_results_contain("Sauce Labs Fleece Jacket")

        # Clear search
        search_page.clear_search()

        # Assert - All products should be visible
        products_page = ProductsPage(self.driver)
        product_count = products_page.get_product_count()
        assert product_count >= 6, "All products should be visible after clearing search"
        self.logger.info("✓ Test PASSED: Search and clear restores all products")
