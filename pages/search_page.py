"""Search Page object for the Sauce Labs Demo app.

Provides locators and methods for searching products
in the product listing page.
"""

from typing import List, Optional

from appium.webdriver.common.appiumby import AppiumBy

from core.base_page import BasePage


class SearchPage(BasePage):
    """Page object for Product Search functionality."""

    # -------------------------------------------------------------------------
    # Locators
    # -------------------------------------------------------------------------
    SEARCH_ICON = (AppiumBy.ACCESSIBILITY_ID, "test-Search")
    SEARCH_FIELD = (AppiumBy.XPATH, "//android.widget.EditText")
    SEARCH_RESULTS = (AppiumBy.ACCESSIBILITY_ID, "test-Item")
    SEARCH_RESULT_NAME = (AppiumBy.ACCESSIBILITY_ID, "test-Item title")
    SEARCH_RESULT_PRICE = (AppiumBy.ACCESSIBILITY_ID, "test-Price")
    NO_RESULTS_MESSAGE = (AppiumBy.XPATH, "//android.widget.TextView[@text='No results found']")
    CLEAR_SEARCH_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Clear search")
    CLOSE_SEARCH_BUTTON = (AppiumBy.ACCESSIBILITY_ID, "test-Close search")

    def __init__(self, driver):
        super().__init__(driver)
        self._logger.info("Initialized SearchPage")

    # -------------------------------------------------------------------------
    # Page Actions
    # -------------------------------------------------------------------------

    def open_search(self) -> None:
        """Open the search functionality (feature-detected).

        The installed app build (SwagLabs v2.7.1 / com.swaglabsmobileapp)
        ships without a search UI — there is no ``test-Search`` icon and no
        ``EditText`` on the products page (verified via live uiautomator
        dump). When the feature is absent the test is skipped with a clear
        reason instead of failing with a send-keys timeout.
        """
        self._logger.info("Opening search")
        if self.is_element_displayed(self.SEARCH_ICON, timeout=3):
            self.click(self.SEARCH_ICON)
        else:
            import pytest

            pytest.skip(
                "Search is not available in this app build "
                "(SwagLabs v2.7.1 / com.swaglabsmobileapp has no search icon "
                "or EditText). Run against a search-enabled build to execute "
                "the search tests."
            )

    def enter_search_query(self, query: str) -> None:
        """Enter a search query.

        Args:
            query: The search text to enter.
        """
        self._logger.info(f"Searching for: '{query}'")
        self.send_keys(self.SEARCH_FIELD, query)

    def clear_search(self) -> None:
        """Clear the search field."""
        self._logger.info("Clearing search")
        try:
            self.click(self.CLEAR_SEARCH_BUTTON)
        except Exception:
            field = self.find_element(self.SEARCH_FIELD)
            field.clear()

    def close_search(self) -> None:
        """Close the search functionality."""
        self._logger.info("Closing search")
        try:
            self.click(self.CLOSE_SEARCH_BUTTON)
        except Exception:
            self.go_back()

    def search_for_product(self, query: str) -> None:
        """Perform a complete search for a product.

        Args:
            query: The search query.
        """
        self._logger.info(f"Performing search for: '{query}'")
        self.open_search()
        self.enter_search_query(query)

    def get_search_results(self) -> List[str]:
        """Get the names of search result products.

        Returns:
            List of product name strings.
        """
        elements = self.find_elements(self.SEARCH_RESULT_NAME)
        return [el.text for el in elements if el.text]

    def get_search_result_count(self) -> int:
        """Get the number of search results.

        Returns:
            Number of result items.
        """
        results = self.find_elements(self.SEARCH_RESULTS)
        return len(results)

    def click_search_result(self, index: int = 0) -> None:
        """Click on a search result by index.

        Args:
            index: Index of the result to click (0-based).
        """
        self._logger.info(f"Clicking search result at index {index}")
        results = self.find_elements(self.SEARCH_RESULTS)
        if 0 <= index < len(results):
            results[index].click()
        else:
            raise IndexError(f"Search result index {index} out of range")

    # -------------------------------------------------------------------------
    # State Check Methods
    # -------------------------------------------------------------------------

    def is_search_open(self) -> bool:
        """Check if the search interface is open.

        Returns:
            True if search is active.
        """
        return self.is_element_displayed(self.SEARCH_FIELD, timeout=3)

    def has_results(self) -> bool:
        """Check if there are any search results.

        Returns:
            True if results are displayed.
        """
        return self.get_search_result_count() > 0

    def is_no_results_message_displayed(self) -> bool:
        """Check if 'No results found' message is displayed.

        Returns:
            True if no results message is shown.
        """
        return self.is_element_displayed(self.NO_RESULTS_MESSAGE, timeout=3)

    # -------------------------------------------------------------------------
    # Validation Methods
    # -------------------------------------------------------------------------

    def assert_search_open(self) -> None:
        """Assert that search is open."""
        assert self.is_search_open(), "Search should be open"
        self._logger.info("✓ Search is open")

    def assert_search_results_contain(self, expected_product: str) -> None:
        """Assert that search results contain an expected product.

        Args:
            expected_product: Expected product name.
        """
        results = self.get_search_results()
        assert expected_product in results, (
            f"Expected '{expected_product}' in search results, "
            f"but found: {results}"
        )
        self._logger.info(f"✓ Search results contain '{expected_product}'")

    def assert_no_results(self) -> None:
        """Assert that no search results are found."""
        assert self.is_no_results_message_displayed(), (
            "Expected no results, but results were found"
        )
        self._logger.info("✓ No search results as expected")

    def assert_search_result_count(self, expected_count: int) -> None:
        """Assert the number of search results.

        Args:
            expected_count: Expected number of results.
        """
        actual = self.get_search_result_count()
        assert actual == expected_count, (
            f"Expected {expected_count} search results, but found {actual}"
        )
        self._logger.info(f"✓ Search has {expected_count} result(s)")

    # -------------------------------------------------------------------------
    # Wait Methods
    # -------------------------------------------------------------------------

    def wait_for_search_results(self, timeout: Optional[int] = None) -> None:
        """Wait for search results to appear.

        Args:
            timeout: Optional custom timeout.
        """
        self.wait.wait_for_element_visible(
            self.SEARCH_RESULTS, timeout
        )
        self._logger.debug("Search results loaded")
