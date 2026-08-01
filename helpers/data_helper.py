"""Data Helper for managing test data across different formats.

Provides a unified interface to access test data from YAML, JSON,
and Excel sources with caching and transformation utilities.
"""

from typing import Any, Dict, List, Optional

from utils.yaml_reader import YamlReader
from utils.json_reader import JsonReader
from utils.excel_reader import ExcelReader


class DataHelper:
    """Unified helper for accessing test data from multiple formats."""

    def __init__(self):
        self._yaml = YamlReader()
        self._json = JsonReader()
        self._excel = ExcelReader()

    # -------------------------------------------------------------------------
    # User Data
    # -------------------------------------------------------------------------

    def get_valid_users(self) -> List[Dict[str, Any]]:
        """Get all valid user credentials.

        Returns:
            List of valid user dicts.
        """
        return self._yaml.get_users()

    def get_valid_user(self, user_type: str = "standard") -> Dict[str, str]:
        """Get a specific valid user by type.

        Args:
            user_type: Type of user (standard, locked, problem, etc.).

        Returns:
            User dict with username and password.
        """
        users = self.get_valid_users()
        for user in users:
            if user.get("type") == user_type:
                return user
        return {"username": "", "password": ""}

    def get_invalid_users(self) -> List[Dict[str, Any]]:
        """Get all invalid user test data.

        Returns:
            List of invalid user dicts with expected errors.
        """
        return self._yaml.get_invalid_users()

    # -------------------------------------------------------------------------
    # Product Data
    # -------------------------------------------------------------------------

    def get_products(self) -> List[Dict[str, Any]]:
        """Get all product test data.

        Returns:
            List of product dicts.
        """
        return self._yaml.get_products()

    def get_product_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Get a specific product by name.

        Args:
            name: Product name to find.

        Returns:
            Product dict or None.
        """
        products = self.get_products()
        for product in products:
            if product.get("name") == name:
                return product
        return None

    def get_product_names(self) -> List[str]:
        """Get list of all product names.

        Returns:
            List of product name strings.
        """
        return [p["name"] for p in self.get_products() if "name" in p]

    def get_backpack(self) -> Optional[Dict[str, Any]]:
        """Get the Sauce Labs Backpack product data."""
        return self.get_product_by_name("Sauce Labs Backpack")

    def get_bike_light(self) -> Optional[Dict[str, Any]]:
        """Get the Sauce Labs Bike Light product data."""
        return self.get_product_by_name("Sauce Labs Bike Light")

    # -------------------------------------------------------------------------
    # Checkout Data
    # -------------------------------------------------------------------------

    def get_valid_checkout_info(self, index: int = 0) -> Dict[str, Any]:
        """Get valid checkout information.

        Args:
            index: Index of the checkout data entry.

        Returns:
            Dict with first_name, last_name, zip_code.
        """
        return self._yaml.get_checkout_info().get("valid", [{}])[index]

    def get_invalid_checkout_info(self, index: int = 0) -> Dict[str, Any]:
        """Get invalid checkout information.

        Args:
            index: Index of the invalid data entry.

        Returns:
            Dict with fields and expected_error.
        """
        return self._yaml.get_checkout_info().get("invalid", [{}])[index]

    # -------------------------------------------------------------------------
    # JSON Data Access
    # -------------------------------------------------------------------------

    def get_json_test_data(self) -> Dict[str, Any]:
        """Get test data from JSON file.

        Returns:
            Dict with all JSON test data.
        """
        return self._json.get_test_data()

    def get_json_login_data(self) -> Dict[str, Any]:
        """Get login test data from JSON.

        Returns:
            Dict with login test data.
        """
        data = self.get_json_test_data()
        return data.get("login", {})

    def get_json_product_data(self) -> Dict[str, Any]:
        """Get product test data from JSON.

        Returns:
            Dict with product test data.
        """
        data = self.get_json_test_data()
        return data.get("products", {})

    def get_json_checkout_data(self) -> Dict[str, Any]:
        """Get checkout test data from JSON.

        Returns:
            Dict with checkout test data.
        """
        data = self.get_json_test_data()
        return data.get("checkout", {})

    # -------------------------------------------------------------------------
    # Excel Data Access
    # -------------------------------------------------------------------------

    def get_excel_data(self, filename: str, sheet: str = "Sheet1") -> Optional[List[Dict[str, Any]]]:
        """Get data from an Excel file.

        Args:
            filename: Excel file name.
            sheet: Sheet name.

        Returns:
            List of row dicts or None.
        """
        return self._excel.read_sheet(filename, sheet)

    def clear_all_caches(self) -> None:
        """Clear all reader caches."""
        self._yaml.clear_cache()
        self._json.clear_cache()
        self._excel.clear_cache()
