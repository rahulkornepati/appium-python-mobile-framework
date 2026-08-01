"""Logout test cases for the Sauce Labs Demo app.

Tests logout functionality via the navigation drawer menu.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.menu_page import MenuPage


@pytest.mark.navigation
@pytest.mark.regression
class TestLogout(BaseTest):
    """Test class for Logout functionality."""

    def _after_setup(self) -> None:
        """Setup: Login with standard user."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

    @pytest.mark.smoke
    def test_logout_successfully(self) -> None:
        """Test successful logout flow.

        Steps:
        1. Open menu
        2. Click Logout
        3. Verify redirect to login page
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        menu_page = MenuPage(self.driver)
        login_page = LoginPage(self.driver)

        # Act
        products_page.assert_products_page_displayed()
        menu_page.logout()

        # Assert
        login_page.assert_login_page_displayed()
        self.logger.info("✓ Test PASSED: Logout successful")

    def test_logout_and_relogin(self) -> None:
        """Test logout then login again.

        Steps:
        1. Logout
        2. Login again
        3. Verify products page
        """
        # Arrange
        menu_page = MenuPage(self.driver)
        login_page = LoginPage(self.driver)
        products_page = ProductsPage(self.driver)

        # Act - Logout
        menu_page.logout()
        login_page.assert_login_page_displayed()

        # Act - Login again
        login_page.login_with_standard_user()

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Logout and re-login successful")

    def test_logout_from_different_screens(self) -> None:
        """Test logout from the products screen.

        Steps:
        1. On products page, open menu
        2. Click Logout
        3. Verify login page is displayed
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        menu_page = MenuPage(self.driver)
        login_page = LoginPage(self.driver)

        # Act
        products_page.assert_products_page_displayed()
        menu_page.logout()

        # Assert
        login_page.assert_login_page_displayed()
        self.logger.info("✓ Test PASSED: Logout from products screen")

    def test_logout_clears_cart(self) -> None:
        """Test that logging out clears the cart state.

        Steps:
        1. Add a product to cart
        2. Logout
        3. Login again
        4. Verify cart is empty
        """
        # Arrange
        products_page = ProductsPage(self.driver)
        menu_page = MenuPage(self.driver)
        login_page = LoginPage(self.driver)

        # Act - Add product and logout
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.assert_cart_badge_count(1)
        menu_page.logout()
        login_page.assert_login_page_displayed()

        # Login again
        login_page.login_with_standard_user()

        # Assert
        assert products_page.get_cart_count() == 0, "Cart should be empty after re-login"
        self.logger.info("✓ Test PASSED: Logout clears cart state")
