"""
ScreenshotManager — Enterprise screenshot capture with automatic report attachment.

Captures screenshots on:
  - Test failure
  - Assertion failure
  - Unexpected exception
  - Teardown failure

Ensures:
  - Screenshots are ALWAYS captured before the driver quits
  - Screenshots are attached to HTML reports (pytest-html)
  - Screenshots are saved with unique, descriptive filenames
  - Screenshots are stored in the report's screenshot directory
  - Relative paths are used in HTML reports (no broken links)
  - Screenshot errors NEVER suppress the original test failure
"""

import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from utils.logger import get_logger


class ScreenshotManager:
    """Enterprise screenshot capture and report attachment manager.

    Usage::

        sm = ScreenshotManager(report_dir=Path("reports/run_id"))
        sm.capture_on_failure(driver, test_name="test_login")

    Integrates with pytest-html for automatic screenshot embedding.
    """

    def __init__(self, screenshot_dir: Optional[Path] = None):
        self._logger = get_logger(__name__)
        self._screenshot_dir = screenshot_dir or Path.cwd() / "reports" / "screenshots"
        self._screenshot_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def capture(
        self,
        driver: Any,
        test_name: str = "screenshot",
        suffix: str = "",
        device_name: str = "",
    ) -> Optional[Path]:
        """Capture a screenshot and save it with a descriptive filename.

        Filename format: ``<TestName><suffix>_<timestamp>_<DeviceName>.png``
        e.g. ``test_login_FAILURE_20260729_224015_OnePlus9.png``

        Screenshots are ALWAYS saved inside the screenshot directory passed
        to the constructor (which, in production, is the current execution
        folder's ``screenshots/`` subdir — never a shared ``reports/screenshots``).

        Args:
            driver: Appium WebDriver instance.
            test_name: Test name for the filename.
            suffix: Optional suffix (e.g., ``_FAILURE``, ``_TEARDOWN``).
            device_name: Optional device name/model appended to the filename.

        Returns:
            Path to the screenshot file, or None on failure.
        """
        if driver is None:
            self._logger.warning("Cannot capture screenshot: driver is None")
            return None

        # Millisecond precision + thread id guard against filename
        # collisions when multiple xdist workers capture in the same second.
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]
        timestamp += f"_t{threading.get_ident()}"
        safe_name = self._sanitize_filename(f"{test_name}{suffix}")
        safe_device = self._sanitize_filename(device_name) if device_name else ""
        parts = [safe_name, timestamp]
        if safe_device:
            parts.append(safe_device)
        filename = "_".join(parts) + ".png"
        filepath = self._screenshot_dir / filename

        try:
            driver.save_screenshot(str(filepath))
            self._logger.info(
                f"Capturing screenshot... Saved {filepath}"
            )
            return filepath
        except Exception as e:
            self._logger.error(f"Failed to capture screenshot: {e}")
            return None

    def capture_on_failure(
        self,
        driver: Any,
        test_name: str = "test",
        exception: Optional[Exception] = None,
        device_name: str = "",
    ) -> Optional[Path]:
        """Capture a screenshot specifically for a test failure.

        Args:
            driver: Appium WebDriver instance.
            test_name: Name of the failed test.
            exception: The exception that caused the failure (for logging).
            device_name: Optional device name/model for the filename.

        Returns:
            Path to the screenshot file, or None on failure.
        """
        screenshot_path = self.capture(
            driver, test_name, suffix="_FAILURE", device_name=device_name
        )
        if screenshot_path and exception:
            self._logger.debug(
                f"Failure screenshot for '{test_name}': {exception.__class__.__name__}"
            )
        return screenshot_path

    def capture_on_assertion(
        self,
        driver: Any,
        test_name: str = "test",
        message: str = "",
    ) -> Optional[Path]:
        """Capture a screenshot for an assertion failure.

        Args:
            driver: Appium WebDriver instance.
            test_name: Name of the test.
            message: Assertion error message.

        Returns:
            Path to the screenshot file.
        """
        return self.capture(driver, test_name, suffix="_ASSERTION")

    def capture_on_teardown(
        self,
        driver: Any,
        test_name: str = "test",
        has_failed: bool = False,
    ) -> Optional[Path]:
        """Capture a screenshot during teardown if the test failed.

        This is a safety net — captures the screen state before the driver quits,
        even if the main failure screenshot was already captured.

        Args:
            driver: Appium WebDriver instance.
            test_name: Name of the test.
            has_failed: Whether the test has already failed.

        Returns:
            Path to the screenshot file.
        """
        if has_failed:
            return self.capture(driver, test_name, suffix="_TEARDOWN")
        return None

    # ------------------------------------------------------------------
    # HTML Report Attachment
    # ------------------------------------------------------------------

    def attach_to_html_report(
        self,
        item: Any,
        report: Any,
        screenshot_path: Path,
        html_plugin: Any,
    ) -> None:
        """Attach a screenshot to the pytest-html report.

        Uses a relative path if possible to avoid broken links when
        reports are moved or shared.

        Args:
            item: The pytest Item.
            report: The TestReport.
            screenshot_path: Path to the screenshot file.
            html_plugin: The pytest-html plugin instance.
        """
        if html_plugin is None:
            return

        try:
            # Use relative path from the report to the screenshot
            report_dir = getattr(item.config, "_report_dir", None)
            if report_dir:
                rel_path = Path(screenshot_path).relative_to(report_dir)
                image_path = str(rel_path.as_posix())
            else:
                image_path = str(screenshot_path)

            extras = getattr(report, "extras", [])
            extras.append(
                html_plugin.extras.image(image_path, name="Failure Screenshot")
            )
            report.extras = extras
            self._logger.debug(f"Screenshot attached to HTML report: {image_path}")
        except Exception as e:
            self._logger.warning(f"Failed to attach screenshot to HTML report: {e}")

    # ------------------------------------------------------------------
    # Batch operations
    # ------------------------------------------------------------------

    def capture_all_open_sessions(
        self,
        drivers: Dict[Any, Any],
        test_name: str = "session",
    ) -> Dict[Any, Optional[Path]]:
        """Capture screenshots for all active driver sessions.

        Useful during global teardown or parallel execution.

        Args:
            drivers: Dict mapping thread_id/session_id -> driver.
            test_name: Base test name.

        Returns:
            Dict mapping driver -> screenshot path.
        """
        results: dict[Any, Optional[Path]] = {}
        for session_id, driver in drivers.items():
            path = self.capture(driver, f"{test_name}_session_{session_id}")
            results[driver] = path
        return results

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_filename(name: str) -> str:
        """Remove characters that are invalid in filenames.

        Args:
            name: Raw filename string.

        Returns:
            Sanitized filename (max 100 chars).
        """
        safe = re.sub(r"[^A-Za-z0-9_.\-]+", "_", name)
        return safe.strip("_")[:100]
