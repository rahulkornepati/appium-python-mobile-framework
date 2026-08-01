"""Excel file reader utility for data-driven testing.

Provides functionality to read test data from Excel spreadsheets
for data-driven test scenarios.
"""

import os
from typing import Any, Dict, List, Optional
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from utils.logger import get_logger


class ExcelReader:
    """Utility class for reading Excel files for data-driven testing."""

    def __init__(self, base_dir: str = "resources/excel"):
        self._base_dir = base_dir
        self._cache: Dict[str, Any] = {}
        self._logger = get_logger(__name__)

    def read_sheet(
        self, filename: str, sheet_name: str = "Sheet1", cache: bool = True
    ) -> Optional[List[Dict[str, Any]]]:
        """Read an Excel sheet and return its contents as a list of dictionaries.

        Args:
            filename: Name of the Excel file.
            sheet_name: Name of the sheet to read.
            cache: Whether to cache the result.

        Returns:
            List of dictionaries where each dict represents a row with column headers as keys.
        """
        if not filename.endswith((".xlsx", ".xls")):
            filename += ".xlsx"

        filepath = os.path.join(self._base_dir, filename)
        cache_key = f"{filepath}::{sheet_name}"

        if cache and cache_key in self._cache:
            return self._cache[cache_key]

        if not os.path.exists(filepath):
            self._logger.error(f"Excel file not found: {filepath}")
            return None

        try:
            workbook = load_workbook(filepath, read_only=True, data_only=True)

            if sheet_name not in workbook.sheetnames:
                self._logger.error(
                    f"Sheet '{sheet_name}' not found in {filepath}. "
                    f"Available sheets: {workbook.sheetnames}"
                )
                workbook.close()
                return None

            sheet = workbook[sheet_name]
            rows = list(sheet.iter_rows(values_only=True))

            if not rows:
                workbook.close()
                return []

            # First row is header
            headers = [str(h) if h is not None else "" for h in rows[0]]
            result = []

            for row in rows[1:]:
                if any(cell is not None for cell in row):
                    row_dict = {}
                    for i, cell in enumerate(row):
                        if i < len(headers):
                            row_dict[headers[i]] = cell
                    result.append(row_dict)

            workbook.close()

            if cache:
                self._cache[cache_key] = result

            self._logger.debug(
                f"Loaded {len(result)} rows from {filepath} [{sheet_name}]"
            )
            return result

        except InvalidFileException as e:
            self._logger.error(f"Invalid Excel file {filepath}: {e}")
            return None
        except Exception as e:
            self._logger.error(f"Error reading Excel file {filepath}: {e}")
            return None

    def read_all_sheets(self, filename: str) -> Optional[Dict[str, List[Dict[str, Any]]]]:
        """Read all sheets from an Excel file.

        Args:
            filename: Name of the Excel file.

        Returns:
            Dictionary mapping sheet names to their data.
        """
        if not filename.endswith((".xlsx", ".xls")):
            filename += ".xlsx"

        filepath = os.path.join(self._base_dir, filename)

        if not os.path.exists(filepath):
            self._logger.error(f"Excel file not found: {filepath}")
            return None

        try:
            workbook = load_workbook(filepath, read_only=True, data_only=True)
            result: Dict[str, List[Dict[str, Any]]] = {}

            for sheet_name in workbook.sheetnames:
                data = self.read_sheet(filename, sheet_name, cache=False)
                if data:
                    result[sheet_name] = data

            workbook.close()
            return result

        except Exception as e:
            self._logger.error(f"Error reading Excel file {filepath}: {e}")
            return None

    def clear_cache(self) -> None:
        """Clear the file cache."""
        self._cache.clear()
        self._logger.debug("Excel reader cache cleared.")
