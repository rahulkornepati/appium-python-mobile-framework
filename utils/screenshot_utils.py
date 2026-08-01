"""Screenshot utility for capturing and storing screenshots during test execution.

Automatically captures screenshots on test failures and stores them
with timestamps for reporting and debugging.
"""

import os
from datetime import datetime
from typing import Any, Optional
from utils.logger import get_logger


class ScreenshotUtils:
    """Utility class for capturing screenshots during test execution."""

    def __init__(self, screenshot_dir: str = ""):
        # Default to the current execution folder's screenshots directory.
        # conftest.py sets PYTEST_SCREENSHOT_DIR to "<report_dir>/screenshots"
        # for every run. If unavailable (e.g. standalone usage), fall back to
        # the legacy shared location for backward compatibility.
        if not screenshot_dir:
            screenshot_dir = os.environ.get("PYTEST_SCREENSHOT_DIR", "reports/screenshots")
        self._screenshot_dir = screenshot_dir
        self._logger = get_logger(__name__)
        self._ensure_dir()

    def _ensure_dir(self) -> None:
        """Ensure the screenshot directory exists."""
        os.makedirs(self._screenshot_dir, exist_ok=True)

    def capture_screenshot(
        self, driver: Any, test_name: str = "screenshot"
    ) -> Optional[str]:
        """Capture a screenshot and save it with a timestamp.

        Args:
            driver: The Appium WebDriver instance.
            test_name: Name of the test for the screenshot filename.

        Returns:
            The file path of the saved screenshot, or None if failed.
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        filename = f"{test_name}_{timestamp}.png"
        filepath = os.path.join(self._screenshot_dir, filename)

        try:
            driver.save_screenshot(filepath)
            self._logger.info(f"Screenshot saved: {filepath}")
            return filepath
        except Exception as e:
            self._logger.error(f"Failed to capture screenshot: {e}")
            return None

    def capture_screenshot_on_failure(
        self, driver: Any, test_name: str
    ) -> Optional[str]:
        """Capture a screenshot specifically for a test failure.

        Args:
            driver: The Appium WebDriver instance.
            test_name: Name of the failed test.

        Returns:
            The file path of the saved screenshot.
        """
        failure_filename = f"FAILURE_{test_name}"
        return self.capture_screenshot(driver, failure_filename)

    def get_latest_screenshot(self) -> Optional[str]:
        """Get the path to the most recently captured screenshot."""
        if not os.path.exists(self._screenshot_dir):
            return None

        screenshots = [
            os.path.join(self._screenshot_dir, f)
            for f in os.listdir(self._screenshot_dir)
            if f.endswith(".png")
        ]

        if not screenshots:
            return None

        return max(screenshots, key=os.path.getctime)

    def get_all_screenshots(self) -> list[str]:
        """Get a list of all screenshot file paths."""
        if not os.path.exists(self._screenshot_dir):
            return []

        return sorted(
            [
                os.path.join(self._screenshot_dir, f)
                for f in os.listdir(self._screenshot_dir)
                if f.endswith(".png")
            ],
            key=os.path.getctime,
        )

    def clean_screenshots(self) -> int:
        """Remove all screenshots from the directory.

        Returns:
            Number of files removed.
        """
        count = 0
        for f in os.listdir(self._screenshot_dir):
            filepath = os.path.join(self._screenshot_dir, f)
            if os.path.isfile(filepath) and f.endswith(".png"):
                os.remove(filepath)
                count += 1
        self._logger.info(f"Cleaned {count} screenshot file(s)")
        return count
