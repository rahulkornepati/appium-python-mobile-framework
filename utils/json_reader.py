"""JSON file reader utility.

Provides a centralized way to read JSON data files for test data
and configuration.
"""

import json
import os
from typing import Any, Dict, Optional
from utils.logger import get_logger


class JsonReader:
    """Utility class for reading JSON files."""

    def __init__(self, base_dir: str = "resources/json"):
        self._base_dir = base_dir
        self._cache: Dict[str, Any] = {}
        self._logger = get_logger(__name__)

    def read(self, filename: str) -> Optional[Dict[str, Any]]:
        """Read a JSON file and return its contents.

        Args:
            filename: Name of the JSON file (with or without .json extension).

        Returns:
            Dict containing the JSON data, or None if file not found.
        """
        if not filename.endswith(".json"):
            filename += ".json"

        filepath = os.path.join(self._base_dir, filename)

        # Check cache
        if filepath in self._cache:
            return self._cache[filepath]

        if not os.path.exists(filepath):
            self._logger.error(f"JSON file not found: {filepath}")
            return None

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._cache[filepath] = data
                self._logger.debug(f"Loaded JSON file: {filepath}")
                return data
        except json.JSONDecodeError as e:
            self._logger.error(f"Error parsing JSON file {filepath}: {e}")
            return None
        except Exception as e:
            self._logger.error(f"Error reading JSON file {filepath}: {e}")
            return None

    def get_test_data(self) -> Dict[str, Any]:
        """Get test data from the main test data file."""
        data = self.read("test_data.json")
        if data:
            return data.get("test_data", {})
        return {}

    def clear_cache(self) -> None:
        """Clear the file cache."""
        self._cache.clear()
        self._logger.debug("JSON reader cache cleared.")
