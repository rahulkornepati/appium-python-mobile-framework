"""Retry utility for handling flaky tests and transient failures.

Provides decorator and utility methods to retry failed operations
with configurable backoff strategies.
"""

import functools
import time
from typing import Any, Callable, Optional, Tuple, Type, Union

from utils.logger import get_logger


class RetryUtility:
    """Utility class for retrying failed operations.

    Supports custom retry counts, delays, backoff strategies,
    and specific exception types to retry on.
    """

    def __init__(
        self,
        retries: int = 3,
        delay: float = 1.0,
        backoff_factor: float = 2.0,
        retry_on: Optional[Tuple[Type[Exception], ...]] = None,
    ):
        self._retries = retries
        self._delay = delay
        self._backoff_factor = backoff_factor
        self._retry_on = retry_on or (Exception,)
        self._logger = get_logger(__name__)

    def execute(
        self, func: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        """Execute a function with retry logic.

        Args:
            func: The function to execute.
            *args: Positional arguments for the function.
            **kwargs: Keyword arguments for the function.

        Returns:
            The return value of the function.

        Raises:
            Exception: The last exception if all retries fail.
        """
        last_exception = None
        current_delay = self._delay

        for attempt in range(1, self._retries + 1):
            try:
                result = func(*args, **kwargs)
                if attempt > 1:
                    self._logger.info(
                        f"Operation succeeded on attempt {attempt}/{self._retries}"
                    )
                return result
            except self._retry_on as e:
                last_exception = e
                if attempt < self._retries:
                    self._logger.warning(
                        f"Attempt {attempt}/{self._retries} failed: {e}. "
                        f"Retrying in {current_delay:.1f}s..."
                    )
                    time.sleep(current_delay)
                    current_delay *= self._backoff_factor
                else:
                    self._logger.error(
                        f"All {self._retries} attempts failed. Last error: {e}"
                    )

        raise last_exception  # type: ignore

    def is_successful(
        self, func: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> bool:
        """Check if a function executes successfully within retry limits.

        Args:
            func: The function to execute.
            *args: Positional arguments for the function.
            **kwargs: Keyword arguments for the function.

        Returns:
            True if the function succeeded, False otherwise.
        """
        try:
            self.execute(func, *args, **kwargs)
            return True
        except Exception:
            return False


def retry(
    retries: int = 3,
    delay: float = 1.0,
    backoff_factor: float = 2.0,
    retry_on: Optional[Tuple[Type[Exception], ...]] = None,
) -> Callable:
    """Decorator for retrying a function on failure.

    Args:
        retries: Number of retry attempts.
        delay: Initial delay between retries in seconds.
        backoff_factor: Multiplier for exponential backoff.
        retry_on: Tuple of exception types to retry on.

    Usage:
        @retry(retries=3, delay=1.0)
        def flaky_function():
            ...
    """

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            utility = RetryUtility(retries, delay, backoff_factor, retry_on)
            return utility.execute(func, *args, **kwargs)

        return wrapper

    return decorator
