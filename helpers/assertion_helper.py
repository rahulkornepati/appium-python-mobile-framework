"""Assertion Helper for reusable test assertions.

Provides common assertion methods used across test cases
with detailed logging and reporting.
"""

from typing import Any, List, Optional

from utils.logger import get_logger


class AssertionHelper:
    """Reusable assertion methods for test validation."""

    def __init__(self):
        self._logger = get_logger(__name__)

    def assert_equal(
        self,
        actual: Any,
        expected: Any,
        message: Optional[str] = None,
        take_screenshot: bool = False,
    ) -> bool:
        """Assert that actual equals expected.

        Args:
            actual: Actual value.
            expected: Expected value.
            message: Custom error message.
            take_screenshot: Whether to capture screenshot on failure.

        Returns:
            True if assertion passes.

        Raises:
            AssertionError if values don't match.
        """
        msg = message or f"Expected '{expected}', but got '{actual}'"
        try:
            assert actual == expected, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_not_equal(
        self,
        actual: Any,
        unexpected: Any,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that actual does NOT equal unexpected.

        Args:
            actual: Actual value.
            unexpected: Unexpected value.
            message: Custom error message.

        Returns:
            True if assertion passes.
        """
        msg = message or f"Value should not be '{unexpected}', but it was '{actual}'"
        try:
            assert actual != unexpected, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_true(
        self,
        condition: bool,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that a condition is True.

        Args:
            condition: Boolean condition.
            message: Custom error message.

        Returns:
            True if assertion passes.
        """
        msg = message or f"Expected True, but got False"
        try:
            assert condition, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_false(
        self,
        condition: bool,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that a condition is False.

        Args:
            condition: Boolean condition.
            message: Custom error message.

        Returns:
            True if assertion passes.
        """
        msg = message or f"Expected False, but got True"
        try:
            assert not condition, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_in(
        self,
        item: Any,
        container: Any,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that an item is in a container.

        Args:
            item: Item to find.
            container: Container to search.
            message: Custom error message.

        Returns:
            True if assertion passes.
        """
        msg = message or f"Expected '{item}' to be in '{container}'"
        try:
            assert item in container, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_not_in(
        self,
        item: Any,
        container: Any,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that an item is NOT in a container.

        Args:
            item: Item that should not be present.
            container: Container to search.
            message: Custom error message.

        Returns:
            True if assertion passes.
        """
        msg = message or f"Expected '{item}' to NOT be in '{container}'"
        try:
            assert item not in container, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_greater_than(
        self,
        actual: float,
        expected: float,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that actual is greater than expected.

        Args:
            actual: Actual value.
            expected: Expected minimum value.
            message: Custom error message.
        """
        msg = message or f"Expected '{actual}' to be greater than '{expected}'"
        try:
            assert actual > expected, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise

    def assert_element_count(
        self,
        elements: List[Any],
        expected_count: int,
        message: Optional[str] = None,
    ) -> bool:
        """Assert that a list of elements has the expected count.

        Args:
            elements: List of elements.
            expected_count: Expected number of elements.
            message: Custom error message.
        """
        actual_count = len(elements)
        msg = message or f"Expected {expected_count} elements, but found {actual_count}"
        try:
            assert actual_count == expected_count, msg
            self._logger.info(f"✓ Assertion passed: {msg}")
            return True
        except AssertionError:
            self._logger.error(f"✗ Assertion failed: {msg}")
            raise
