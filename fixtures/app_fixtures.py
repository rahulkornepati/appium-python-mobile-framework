"""Reusable PyTest fixtures for mobile automation tests.

Provides fixtures for driver management, test data, and common
test setup/teardown operations.
"""

from typing import Any, Dict, Iterator

import pytest

from core.driver_manager import DriverManager
from utils.yaml_reader import YamlReader
from utils.json_reader import JsonReader
from utils.excel_reader import ExcelReader


class AppFixtures:
    """Container for reusable test fixtures."""

    driver_manager = DriverManager()
    yaml_reader = YamlReader()
    json_reader = JsonReader()
    excel_reader = ExcelReader()

    @pytest.fixture(scope="session")
    def driver_manager_fixture(self) -> DriverManager:
        """Fixture providing the DriverManager instance.

        Returns:
            DriverManager singleton.
        """
        return self.driver_manager

    @pytest.fixture(scope="function")
    def yaml_test_data(self) -> YamlReader:
        """Fixture providing YAML test data reader.

        Returns:
            YamlReader instance.
        """
        return self.yaml_reader

    @pytest.fixture(scope="function")
    def json_test_data(self) -> JsonReader:
        """Fixture providing JSON test data reader.

        Returns:
            JsonReader instance.
        """
        return self.json_reader

    @pytest.fixture(scope="function")
    def valid_user(self, request: Any) -> Dict[str, str]:
        """Fixture providing valid user credentials.

        Returns:
            Dict with 'username' and 'password' keys.
        """
        user_type = getattr(request, "param", "standard")
        users = self.yaml_reader.get_users()
        for user in users:
            if user.get("type") == user_type:
                return {
                    "username": user.get("username", ""),
                    "password": user.get("password", ""),
                }
        return {"username": "", "password": ""}

    @pytest.fixture(scope="function")
    def invalid_user(self, request: Any) -> Dict[str, str]:
        """Fixture providing invalid user credentials.

        Returns:
            Dict with username, password, and expected_error.
        """
        index = getattr(request, "param", 0)
        invalid_users = self.yaml_reader.get_invalid_users()
        if 0 <= index < len(invalid_users):
            return invalid_users[index]
        return {"username": "", "password": "", "expected_error": ""}

    @pytest.fixture(scope="function")
    def checkout_info(self, request: Any) -> Dict[str, Any]:
        """Fixture providing checkout information.

        Returns:
            Dict with checkout fields.
        """
        data_type = getattr(request, "param", "valid")
        index = 0 if data_type == "valid" else 0
        checkout_data = self.yaml_reader.get_checkout_info()
        entries = checkout_data.get(data_type, [])
        if 0 <= index < len(entries):
            return entries[index]
        return {}

    @pytest.fixture(scope="function")
    def product(self, request: Any) -> Dict[str, Any]:
        """Fixture providing a product for testing.

        Returns:
            Dict with product data.
        """
        index = getattr(request, "param", 0)
        products = self.yaml_reader.get_products()
        if 0 <= index < len(products):
            return products[index]
        return {}

    @pytest.fixture(scope="function")
    def test_context(self) -> Dict[str, Any]:
        """Fixture providing a clean test context dict.

        Returns:
            Empty dict for storing test context data.
        """
        return {}


# Create singleton instance
app_fixtures = AppFixtures()
