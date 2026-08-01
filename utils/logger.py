"""Centralized logging utility for the framework.

Provides consistent logging across all framework components with
support for console and file handlers, formatted output, and
configurable log levels.
"""

import logging
import os
import sys
from datetime import datetime
from logging.handlers import RotatingFileHandler
from typing import Optional


class Logger:
    """Singleton logger class that provides logging across the framework."""

    _instance: Optional[logging.Logger] = None
    _log_dir: str = "logs"

    @classmethod
    def get_logger(cls, name: str = "MobileAutomation") -> logging.Logger:
        """Get or create a logger instance.

        Args:
            name: The logger name, typically __name__ from the calling module.

        Returns:
            logging.Logger: Configured logger instance.
        """
        if cls._instance is None:
            cls._instance = cls._create_logger(name)
        return cls._instance

    @classmethod
    def _create_logger(cls, name: str) -> logging.Logger:
        """Create and configure the logger with console and file handlers."""
        logger = logging.getLogger(name)
        logger.setLevel(logging.DEBUG)

        # Prevent duplicate handlers
        if logger.handlers:
            return logger

        # Create formatter
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(filename)s:%(lineno)d | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

        # File handler with rotation
        cls._ensure_log_dir()
        log_file = os.path.join(cls._log_dir, "execution.log")
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=5,
            encoding="utf-8",
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

        return logger

    @classmethod
    def _ensure_log_dir(cls) -> None:
        """Ensure the log directory exists."""
        os.makedirs(cls._log_dir, exist_ok=True)

    @classmethod
    def set_log_level(cls, level: int) -> None:
        """Dynamically change the log level."""
        logger = cls.get_logger()
        logger.setLevel(level)
        for handler in logger.handlers:
            handler.setLevel(level)

    @classmethod
    def get_log_file_path(cls) -> str:
        """Get the path to the current log file."""
        return os.path.join(cls._log_dir, "execution.log")


# Convenience functions
def get_logger(name: str = "MobileAutomation") -> logging.Logger:
    """Convenience function to get a logger."""
    return Logger.get_logger(name)
