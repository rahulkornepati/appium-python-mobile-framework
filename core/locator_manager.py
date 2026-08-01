"""
LocatorManager — Enterprise-grade dynamic locator validation with fallback chain.

Whenever element lookup fails, LocatorManager automatically retries with
increasingly robust strategies:

  1. Accessibility ID  (fastest, most reliable)
  2. Resource ID       (Android-specific, stable across versions)
  3. UiSelector        (UiAutomator2 native, supports complex queries)
  4. XPath by text     (fragile — last resort)
  5. XPath by index    (most fragile — absolute last resort)

Logs which strategy succeeded so flaky locators can be identified and fixed.

Design:
  - Pluggable: can be used as a drop-in wrapper for any element lookup.
  - Configurable: fallback chain can be customised per-page or globally.
  - Self-documenting: logs the winning strategy for every lookup.
"""

from typing import Any, Dict, List, Optional, Tuple

from appium.webdriver.common.appiumby import AppiumBy
from selenium.common.exceptions import (
    NoSuchElementException,
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.wait import WebDriverWait

from utils.logger import get_logger


class LocatorStrategy:
    """Represents a single locator strategy with its priority level."""

    def __init__(self, name: str, priority: int, by: str, value_template: str):
        self.name = name
        self.priority = priority
        self.by = by
        self.value_template = value_template

    def format(self, **kwargs: Any) -> Tuple[str, str]:
        """Format the locator value with runtime parameters.

        Returns:
            Tuple of (by, formatted_value).
        """
        return (self.by, self.value_template.format(**kwargs))


# Pre-defined strategy chain (highest to lowest priority)
DEFAULT_STRATEGIES: List[LocatorStrategy] = [
    LocatorStrategy("accessibility_id", 1, AppiumBy.ACCESSIBILITY_ID, "{accessibility_id}"),
    LocatorStrategy("resource_id", 2, AppiumBy.ID, "{resource_id}"),
    LocatorStrategy("android_uiautomator", 3, AppiumBy.ANDROID_UIAUTOMATOR,
                    'new UiSelector().description("{accessibility_id}")'),
    LocatorStrategy("xpath_text", 4, AppiumBy.XPATH,
                    "//*[@text='{text}' or @content-desc='{text}']"),
    LocatorStrategy("xpath_contains_text", 5, AppiumBy.XPATH,
                    "//*[contains(@text, '{text}') or contains(@content-desc, '{text}')]"),
    LocatorStrategy("xpath_index", 6, AppiumBy.XPATH,
                    "({xpath})[{index}]"),
]


class LocatorManager:
    """Enterprise dynamic locator manager with multi-strategy fallback.

    Usage::

        lm = LocatorManager(driver)

        # Direct lookup with automatic fallback
        element = lm.find_element(
            primary_locator=(AppiumBy.ACCESSIBILITY_ID, "test-Username"),
            fallback_data={"text": "Username", "resource_id": "com.swaglabsmobileapp:id/username"}
        )

        # Or use the convenient accessor with auto-repair
        element = lm.find_with_fallback("LoginButton", {
            "accessibility_id": "test-LOGIN",
            "text": "LOGIN",
            "resource_id": "com.swaglabsmobileapp:id/login_button"
        })
    """

    def __init__(
        self,
        driver: Any,
        strategies: Optional[List[LocatorStrategy]] = None,
        timeout: int = 10,
    ):
        self._driver = driver
        self._strategies = strategies or DEFAULT_STRATEGIES
        self._timeout = timeout
        self._logger = get_logger(__name__)
        self._stats: Dict[str, Dict[str, int]] = {}  # element_name -> {strategy -> count}

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def find_element(
        self,
        primary_locator: Tuple[str, str],
        fallback_data: Optional[Dict[str, str]] = None,
        element_name: str = "unknown",
        timeout: Optional[int] = None,
    ) -> WebElement:
        """Find an element with automatic multi-strategy fallback.

        Args:
            primary_locator: The primary (By, value) pair to try first.
            fallback_data: Dict of fallback values keyed by strategy name.
                           E.g., {"text": "LOGIN", "resource_id": "com...id/btn_login"}.
            element_name: Human-readable name for logging/stats.
            timeout: Custom timeout for the lookup.

        Returns:
            The located WebElement.

        Raises:
            NoSuchElementException: If all strategies fail.
        """
        timeout = timeout or self._timeout
        wait = WebDriverWait(self._driver, timeout)

        # Try primary locator first
        try:
            element = wait.until(ec.presence_of_element_located(primary_locator))
            self._log_success(element_name, "primary", primary_locator)
            return element
        except (TimeoutException, NoSuchElementException, StaleElementReferenceException):
            self._log_failure(element_name, "primary", primary_locator)

        # Fallback chain
        if fallback_data:
            for strategy in self._strategies:
                locator = self._try_strategy(strategy, fallback_data)
                if locator:
                    try:
                        element = wait.until(ec.presence_of_element_located(locator))
                        self._log_success(element_name, strategy.name, locator)
                        self._record_strategy_success(element_name, strategy.name)
                        return element
                    except (TimeoutException, NoSuchElementException, StaleElementReferenceException):
                        self._log_failure(element_name, strategy.name, locator)

        raise NoSuchElementException(
            f"Element '{element_name}' not found with any strategy. "
            f"Primary: {primary_locator}, Fallback data: {fallback_data}"
        )

    def find_elements(
        self,
        primary_locator: Tuple[str, str],
        fallback_data: Optional[Dict[str, str]] = None,
        element_name: str = "unknown",
    ) -> List[WebElement]:
        """Find multiple elements with fallback.

        Returns:
            List of matching WebElements (may be empty).
        """
        elements = self._driver.find_elements(*primary_locator)
        if elements:
            return elements

        if fallback_data:
            for strategy in self._strategies:
                locator = self._try_strategy(strategy, fallback_data)
                if locator:
                    elements = self._driver.find_elements(*locator)
                    if elements:
                        self._log_success(element_name, strategy.name, locator)
                        return elements

        return []

    def find_with_fallback(
        self,
        element_name: str,
        locator_map: Dict[str, str],
        timeout: Optional[int] = None,
    ) -> WebElement:
        """Convenience method: pass a dict of strategy→value pairs.

        Example::

            element = lm.find_with_fallback("LoginButton", {
                "accessibility_id": "test-LOGIN",
                "text": "LOGIN",
                "resource_id": "com.swaglabsmobileapp:id/login_btn"
            })
        """
        primary = locator_map.get("accessibility_id") or locator_map.get("id")
        primary_locator = (AppiumBy.ACCESSIBILITY_ID, primary) if primary else None

        if primary_locator:
            try:
                return self.find_element(
                    primary_locator=primary_locator,
                    fallback_data=locator_map,
                    element_name=element_name,
                    timeout=timeout,
                )
            except NoSuchElementException:
                pass

        # No primary — try all strategies directly
        wait = WebDriverWait(self._driver, timeout or self._timeout)
        for strategy in self._strategies:
            locator = self._try_strategy(strategy, locator_map)
            if locator:
                try:
                    element = wait.until(ec.presence_of_element_located(locator))
                    self._log_success(element_name, strategy.name, locator)
                    return element
                except (TimeoutException, NoSuchElementException):
                    continue

        raise NoSuchElementException(f"Element '{element_name}' not found with any fallback strategy")

    # ------------------------------------------------------------------
    # Statistics & Reporting
    # ------------------------------------------------------------------

    def get_strategy_stats(self) -> Dict[str, Dict[str, int]]:
        """Get statistics of which strategies succeeded for which elements.

        Returns:
            Dict mapping element_name -> {strategy_name -> count}.
        """
        return dict(self._stats)

    def print_strategy_report(self) -> None:
        """Print a formatted report of locator strategy usage."""
        self._logger.info("=" * 70)
        self._logger.info("LOCATOR STRATEGY PERFORMANCE REPORT")
        self._logger.info("=" * 70)
        for element_name, strategies in sorted(self._stats.items()):
            self._logger.info(f"  Element: {element_name}")
            for strategy, count in sorted(strategies.items(), key=lambda x: -x[1]):
                self._logger.info(f"    {strategy}: {count} success(es)")
        self._logger.info("=" * 70)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _try_strategy(self, strategy: LocatorStrategy, data: Dict[str, str]) -> Optional[Tuple[str, str]]:
        """Try to format a strategy's locator from the available data.

        Returns:
            A (by, value) tuple if the required data is available, else None.
        """
        value = data.get(strategy.name)
        if value:
            return (strategy.by, strategy.value_template.format(**{strategy.name: value}))

        # Try common aliases
        for alias in ["value", "locator", strategy.name.replace("_", "")]:
            if alias in data:
                return (strategy.by, strategy.value_template.format(**{strategy.name: data[alias]}))

        return None

    def _log_success(self, element_name: str, strategy: str, locator: Tuple[str, str]) -> None:
        """Log a successful element lookup."""
        self._logger.debug(
            f"✅ Found '{element_name}' via {strategy}: {locator}"
        )

    def _log_failure(self, element_name: str, strategy: str, locator: Tuple[str, str]) -> None:
        """Log a failed element lookup."""
        self._logger.debug(
            f"❌ '{element_name}' not found via {strategy}: {locator}"
        )

    def _record_strategy_success(self, element_name: str, strategy: str) -> None:
        """Record a successful strategy for stats tracking."""
        if element_name not in self._stats:
            self._stats[element_name] = {}
        self._stats[element_name][strategy] = self._stats[element_name].get(strategy, 0) + 1


class LocatorRepair:
    """Utility to analyse and repair page object locators.

    Scans all page objects and suggests/automates locator improvements.
    """

    @staticmethod
    def suggest_locator(
        driver: Any,
        current_locator: Tuple[str, str],
        element_name: str = "unknown",
    ) -> Tuple[str, str]:
        """Analyse a failing locator and suggest a better one.

        Uses Appium's page source to find the most stable locator
        for the element.

        Args:
            driver: Appium WebDriver instance.
            current_locator: The current (By, value) pair.
            element_name: Human-readable element name.

        Returns:
            Suggested (By, value) pair.
        """
        logger = get_logger(__name__)
        logger.info(f"Analysing locator for '{element_name}': {current_locator}")

        # Try to find the element by text or content-desc
        by, value = current_locator

        # If accessibility ID failed, check if there's an element with matching text
        if by == AppiumBy.ACCESSIBILITY_ID:
            # Try XPath with the value as text or content-desc
            suggestions = [
                (AppiumBy.XPATH, f"//*[@content-desc='{value}']"),
                (AppiumBy.XPATH, f"//*[@text='{value}']"),
                (AppiumBy.XPATH, f"//*[contains(@text, '{value}')]"),
                (AppiumBy.XPATH, f"//*[contains(@content-desc, '{value}')]"),
            ]
            for suggested_by, suggested_value in suggestions:
                elements = driver.find_elements(suggested_by, suggested_value)
                if elements:
                    logger.info(f"  ✅ Suggested: ({suggested_by}, '{suggested_value}')")
                    return (suggested_by, suggested_value)

        # If resource ID failed, try accessibility ID
        if by == AppiumBy.ID:
            suggestions = [
                (AppiumBy.ACCESSIBILITY_ID, value.split("/")[-1] if "/" in value else value),
                (AppiumBy.XPATH, f"//*[@content-desc='{value.split('/')[-1] if '/' in value else value}']"),
            ]
            for suggested_by, suggested_value in suggestions:
                elements = driver.find_elements(suggested_by, suggested_value)
                if elements:
                    return (suggested_by, suggested_value)

        logger.warning(f"  ❌ Could not suggest better locator for '{element_name}'")
        return current_locator
