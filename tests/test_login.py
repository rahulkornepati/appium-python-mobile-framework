"""Login test cases for the Sauce Labs Demo app.

Tests various login scenarios including valid credentials,
invalid credentials, edge cases, and form validation.
"""

import pytest

from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage
from constants.app_constants import ErrorMessages


@pytest.mark.login
@pytest.mark.smoke
class TestLogin(BaseTest):
    """Test class for Login functionality."""

    @pytest.mark.smoke
    @pytest.mark.sanity
    def test_login_with_valid_credentials(self) -> None:
        """Test login with standard_user credentials.

        Steps:
        1. Enter standard_user username
        2. Enter valid password
        3. Tap Login
        4. Verify products page is displayed
        """
        # Arrange
        login_page = LoginPage(self.driver)
        products_page = ProductsPage(self.driver)
        user = self.get_user_data("standard")

        # Act
        login_page.login(user["username"], user["password"])

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Login with valid credentials")

    @pytest.mark.regression
    def test_login_with_invalid_credentials(self) -> None:
        """Test login with invalid username and password.

        Steps:
        1. Enter invalid username
        2. Enter wrong password
        3. Tap Login
        4. Verify error message is displayed
        """
        # Arrange
        login_page = LoginPage(self.driver)
        invalid_user = self.get_invalid_user_data(0)

        # Act
        login_page.login(invalid_user["username"], invalid_user["password"])

        # Assert
        login_page.assert_error_message(invalid_user["expected_error"])
        self.logger.info("✓ Test PASSED: Login with invalid credentials")

    @pytest.mark.regression
    def test_login_with_empty_username(self) -> None:
        """Test login with empty username field.

        Steps:
        1. Leave username field empty
        2. Enter valid password
        3. Tap Login
        4. Verify username required error
        """
        # Arrange
        login_page = LoginPage(self.driver)
        invalid_user = self.get_invalid_user_data(1)

        # Act
        login_page.login(invalid_user["username"], invalid_user["password"])

        # Assert
        login_page.assert_error_message(invalid_user["expected_error"])
        self.logger.info("✓ Test PASSED: Login with empty username")

    @pytest.mark.regression
    def test_login_with_empty_password(self) -> None:
        """Test login with empty password field.

        Steps:
        1. Enter valid username
        2. Leave password field empty
        3. Tap Login
        4. Verify password required error
        """
        # Arrange
        login_page = LoginPage(self.driver)
        invalid_user = self.get_invalid_user_data(2)

        # Act
        login_page.login(invalid_user["username"], invalid_user["password"])

        # Assert
        login_page.assert_error_message(invalid_user["expected_error"])
        self.logger.info("✓ Test PASSED: Login with empty password")

    @pytest.mark.regression
    def test_login_with_empty_fields(self) -> None:
        """Test login with both fields empty.

        Steps:
        1. Leave both username and password empty
        2. Tap Login
        3. Verify username required error (first validation)
        """
        # Arrange
        login_page = LoginPage(self.driver)
        invalid_user = self.get_invalid_user_data(3)

        # Act
        login_page.login(invalid_user["username"], invalid_user["password"])

        # Assert
        login_page.assert_error_message(invalid_user["expected_error"])
        self.logger.info("✓ Test PASSED: Login with empty fields")

    @pytest.mark.regression
    def test_login_with_locked_out_user(self) -> None:
        """Test login with locked_out_user.

        Steps:
        1. Enter locked_out_user
        2. Enter valid password
        3. Tap Login
        4. Verify locked out error message
        """
        # Arrange
        login_page = LoginPage(self.driver)
        locked_user = self.get_user_data("locked")

        # Act
        login_page.login(locked_user["username"], locked_user["password"])

        # Assert
        assert login_page.is_error_message_displayed(), "Error message should be displayed"
        error_text = login_page.get_error_message()
        assert "locked out" in error_text.lower(), (
            f"Error should mention locked out, got: '{error_text}'"
        )
        self.logger.info("✓ Test PASSED: Locked out user properly blocked")

    @pytest.mark.smoke
    def test_login_page_elements_displayed(self) -> None:
        """Test that all login page elements are displayed.

        Steps:
        1. Launch app to login screen
        2. Verify username field is displayed
        3. Verify password field is displayed
        4. Verify login button is displayed
        """
        # Arrange
        login_page = LoginPage(self.driver)

        # Assert
        login_page.assert_login_page_displayed()
        self.logger.info("✓ Test PASSED: All login page elements displayed")

    @pytest.mark.regression
    @pytest.mark.data_driven
    def test_login_with_problem_user(self) -> None:
        """Test login with problem_user.

        Steps:
        1. Enter problem_user
        2. Enter valid password
        3. Tap Login
        4. Verify products page loads (may have visual glitches)
        """
        # Arrange
        login_page = LoginPage(self.driver)
        products_page = ProductsPage(self.driver)
        user = self.get_user_data("problem")

        # Act
        login_page.login(user["username"], user["password"])

        # Assert
        products_page.assert_products_page_displayed()
        self.logger.info("✓ Test PASSED: Login with problem user")
