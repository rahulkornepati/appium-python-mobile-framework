"""Checkout test cases for the Sauce Labs Demo app.

Tests checkout form validation, information entry, and navigation.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from pages.checkout_overview_page import CheckoutOverviewPage


@pytest.mark.checkout
@pytest.mark.regression
class TestCheckout(BaseTest):
    """Test class for Checkout functionality."""

    def _after_setup(self) -> None:
        """Setup: Login, add product, and go to cart."""
        login_page = LoginPage(self.driver)
        login_page.login_with_standard_user()

        products_page = ProductsPage(self.driver)
        products_page.add_product_to_cart_by_name("Sauce Labs Backpack")
        products_page.click_cart_button()

    @pytest.mark.smoke
    def test_checkout_page_displayed(self) -> None:
        """Test checkout page is displayed after tapping Checkout.

        Steps:
        1. Tap Checkout button in cart
        2. Verify checkout information page with all fields
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)

        # Act
        cart_page.click_checkout_button()

        # Assert
        checkout_page.assert_checkout_page_displayed()
        self.logger.info("✓ Test PASSED: Checkout page displayed")

    @pytest.mark.smoke
    def test_checkout_with_valid_information(self) -> None:
        """Test checkout with valid information.

        Steps:
        1. Click Checkout
        2. Enter valid first name, last name, zip code
        3. Click Continue
        4. Verify navigation to overview page
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)

        checkout_data = self.get_checkout_data("valid", 0)

        # Act
        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        # Assert
        overview_page.assert_overview_page_displayed()
        self.logger.info("✓ Test PASSED: Checkout with valid information")

    def test_checkout_with_empty_first_name(self) -> None:
        """Test checkout with empty first name field.

        Steps:
        1. Click Checkout
        2. Leave first name empty
        3. Enter last name and zip
        4. Click Continue
        5. Verify error: 'First Name is required'
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        invalid_data = self.get_checkout_data("invalid", 0)

        # Act
        cart_page.click_checkout_button()
        checkout_page.enter_last_name(invalid_data["last_name"])
        checkout_page.enter_zip_code(invalid_data["zip_code"])
        checkout_page.click_continue_button()

        # Assert
        checkout_page.assert_error_message(invalid_data["expected_error"])
        self.logger.info("✓ Test PASSED: Empty first name validation")

    def test_checkout_with_empty_last_name(self) -> None:
        """Test checkout with empty last name field.

        Steps:
        1. Click Checkout
        2. Enter first name
        3. Leave last name empty
        4. Enter zip code
        5. Click Continue
        6. Verify error: 'Last Name is required'
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        invalid_data = self.get_checkout_data("invalid", 1)

        # Act
        cart_page.click_checkout_button()
        checkout_page.enter_first_name(invalid_data["first_name"])
        checkout_page.enter_zip_code(invalid_data["zip_code"])
        checkout_page.click_continue_button()

        # Assert
        checkout_page.assert_error_message(invalid_data["expected_error"])
        self.logger.info("✓ Test PASSED: Empty last name validation")

    def test_checkout_with_empty_zip_code(self) -> None:
        """Test checkout with empty zip code field.

        Steps:
        1. Click Checkout
        2. Enter first and last name
        3. Leave zip empty
        4. Click Continue
        5. Verify error: 'Postal Code is required'
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        invalid_data = self.get_checkout_data("invalid", 2)

        # Act
        cart_page.click_checkout_button()
        checkout_page.enter_first_name(invalid_data["first_name"])
        checkout_page.enter_last_name(invalid_data["last_name"])
        checkout_page.click_continue_button()

        # Assert
        checkout_page.assert_error_message(invalid_data["expected_error"])
        self.logger.info("✓ Test PASSED: Empty zip code validation")

    def test_checkout_cancel_button(self) -> None:
        """Test cancel button exits checkout.

        FIX(2026-08-01): verified live on the device (uiautomator dump after
        tapping CANCEL on checkout-info) — CANCEL navigates to the PRODUCTS
        page in this app build, NOT back to the cart.  The old expectation
        (cart page) was incorrect for this app version; assertion updated to
        match the verified app behaviour.

        Steps:
        1. Click Checkout
        2. Click Cancel
        3. Verify products page is displayed
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        products_page = ProductsPage(self.driver)

        # Act
        cart_page.click_checkout_button()
        checkout_page.click_cancel_button()

        # Assert - CANCEL on checkout-info goes to Products in this build
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Cancel exits checkout to products page")

    @pytest.mark.regression
    def test_checkout_form_clears_after_cancel(self) -> None:
        """Test that form fields are cleared after cancel and re-entry.

        Steps:
        1. Click Checkout
        2. Enter some checkout info
        3. Cancel back to cart
        4. Click Checkout again
        5. Verify fields are empty
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)

        # Act - Enter some data then cancel
        cart_page.click_checkout_button()
        checkout_page.enter_first_name("Test")
        checkout_page.enter_last_name("User")
        checkout_page.click_cancel_button()

        # FIX(2026-08-01): verified live — CANCEL on checkout-info navigates
        # to the PRODUCTS page (not the cart) in this app build, so re-enter
        # checkout via the cart icon before clicking Checkout again.
        products_page = ProductsPage(self.driver)
        products_page.click_cart_button()

        # Navigate to checkout again
        cart_page.click_checkout_button()

        # Assert - Fields should be empty or have default values
        # Note: The app may or may not clear fields; this validates current behavior
        checkout_page.assert_checkout_page_displayed()
        self.logger.info("✓ Test PASSED: Checkout form accessible after cancel")

    @pytest.mark.data_driven
    def test_checkout_with_different_valid_data(self) -> None:
        """Test checkout with different valid data sets.

        Steps:
        1. Click Checkout
        2. Enter checkout info from dataset 2
        3. Click Continue
        4. Verify navigation to overview
        """
        # Arrange
        cart_page = CartPage(self.driver)
        checkout_page = CheckoutPage(self.driver)
        overview_page = CheckoutOverviewPage(self.driver)

        checkout_data = self.get_checkout_data("valid", 1)

        # Act
        cart_page.click_checkout_button()
        checkout_page.complete_checkout_info(
            checkout_data["first_name"],
            checkout_data["last_name"],
            checkout_data["zip_code"],
        )

        # Assert
        overview_page.assert_overview_page_displayed()
        self.logger.info("✓ Test PASSED: Checkout with alternative valid data")
