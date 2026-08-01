"""YAML file reader utility.

Provides a centralized way to read YAML data files for test data,
configuration, and other structured data.
"""

import os
from typing import Any, Dict, List, Optional
import yaml
from utils.logger import get_logger


class YamlReader:
    """Utility class for reading YAML files."""

    def __init__(self, base_dir: str = "resources/yaml"):
        self._base_dir = base_dir
        self._cache: Dict[str, Any] = {}
        self._logger = get_logger(__name__)

    def read(self, filename: str) -> Optional[Dict[str, Any]]:
        """Read a YAML file and return its contents.

        Args:
            filename: Name of the YAML file (with or without .yaml extension).

        Returns:
            Dict containing the YAML data, or None if file not found.
        """
        if not filename.endswith((".yaml", ".yml")):
            filename += ".yaml"

        filepath = os.path.join(self._base_dir, filename)

        # Check cache
        if filepath in self._cache:
            return self._cache[filepath]

        if not os.path.exists(filepath):
            self._logger.error(f"YAML file not found: {filepath}")
            return None

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
                self._cache[filepath] = data
                self._logger.debug(f"Loaded YAML file: {filepath}")
                return data
        except yaml.YAMLError as e:
            self._logger.error(f"Error parsing YAML file {filepath}: {e}")
            return None
        except Exception as e:
            self._logger.error(f"Error reading YAML file {filepath}: {e}")
            return None

    def get_users(self) -> List[Dict[str, Any]]:
        """Get user test data."""
        data = self.read("users.yaml")
        if data:
            return data.get("users", [])
        return []

    def get_invalid_users(self) -> List[Dict[str, Any]]:
        """Get invalid user test data."""
        data = self.read("users.yaml")
        if data:
            return data.get("invalid_users", [])
        return []

    def get_products(self) -> List[Dict[str, Any]]:
        """Get product test data."""
        data = self.read("products.yaml")
        if data:
            return data.get("products", [])
        return []

    def get_checkout_info(self) -> Dict[str, Any]:
        """Get checkout test data."""
        data = self.read("checkout.yaml")
        if data:
            return data.get("checkout_info", {})
        return {}

    def get_devices(self) -> List[Dict[str, Any]]:
        """Get device configurations."""
        data = self.read("devices.yaml")
        if data:
            return data.get("devices", [])
        return []

    def clear_cache(self) -> None:
        """Clear the file cache."""
        self._cache.clear()
        self._logger.debug("YAML reader cache cleared.")
