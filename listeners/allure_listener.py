"""Allure listener for integrating Allure reporting with the framework.

Provides helpers for attaching screenshots, logs, and test data
to Allure reports.
"""

import os
from typing import Any, Optional

import allure
from allure_commons.types import AttachmentType

from utils.logger import get_logger


class AllureListener:
    """Helper class for Allure reporting integration."""

    def __init__(self):
        self._logger = get_logger(__name__)

    def attach_screenshot(self, driver: Any, name: str = "Screenshot") -> None:
        """Attach a screenshot to the Allure report.

        Args:
            driver: Appium WebDriver instance.
            name: Name/description for the screenshot.
        """
        try:
            allure.attach(
                driver.get_screenshot_as_png(),
                name=name,
                attachment_type=AttachmentType.PNG,
            )
            self._logger.debug(f"Screenshot attached to Allure: {name}")
        except Exception as e:
            self._logger.warning(f"Failed to attach screenshot to Allure: {e}")

    def attach_text(self, text: str, name: str = "Text") -> None:
        """Attach text content to the Allure report.

        Args:
            text: Text content to attach.
            name: Name/description for the attachment.
        """
        try:
            allure.attach(
                text,
                name=name,
                attachment_type=AttachmentType.TEXT,
            )
        except Exception as e:
            self._logger.warning(f"Failed to attach text to Allure: {e}")

    def attach_html(self, html: str, name: str = "HTML") -> None:
        """Attach HTML content to the Allure report.

        Args:
            html: HTML content to attach.
            name: Name/description for the attachment.
        """
        try:
            allure.attach(
                html,
                name=name,
                attachment_type=AttachmentType.HTML,
            )
        except Exception as e:
            self._logger.warning(f"Failed to attach HTML to Allure: {e}")

    def attach_log_file(self, log_path: Optional[str] = None) -> None:
        """Attach the execution log file to the Allure report.

        Args:
            log_path: Path to the log file.
        """
        log_file = log_path or "logs/execution.log"
        if os.path.exists(log_file):
            try:
                with open(log_file, "r", encoding="utf-8") as f:
                    content = f.read()
                self.attach_text(content[-10000:], "Execution Log (last 10K chars)")
            except Exception as e:
                self._logger.warning(f"Failed to attach log file: {e}")

    @staticmethod
    def add_environment_info(env_data: dict) -> None:
        """Add environment information to Allure report.

        Args:
            env_data: Dictionary of environment key-value pairs.
        """
        try:
            allure_dir = "reports/allure"
            os.makedirs(allure_dir, exist_ok=True)
            env_path = os.path.join(allure_dir, "environment.properties")

            with open(env_path, "w") as f:
                for key, value in env_data.items():
                    f.write(f"{key}={value}\n")

        except Exception as e:
            get_logger().warning(f"Failed to add environment info: {e}")

    @staticmethod
    def add_executor_info(
        name: str = "Local",
        type_: str = "local",
        url: str = "",
    ) -> None:
        """Add executor information to Allure report.

        Args:
            name: Executor name.
            type_: Executor type (local, jenkins, github).
            url: Executor URL.
        """
        try:
            import json
            allure_dir = "reports/allure"
            os.makedirs(allure_dir, exist_ok=True)
            exec_path = os.path.join(allure_dir, "executor.json")

            executor_data = {
                "name": name,
                "type": type_,
                "url": url,
                "buildOrder": 1,
                "buildName": "Mobile Automation Tests",
                "buildUrl": url,
                "reportUrl": "",
                "reportName": "Allure Report",
            }

            with open(exec_path, "w") as f:
                json.dump(executor_data, f, indent=2)

        except Exception as e:
            get_logger().warning(f"Failed to add executor info: {e}")
