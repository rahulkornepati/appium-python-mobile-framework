"""Driver Manager for thread-safe Appium driver lifecycle management.

Implements thread-safe driver creation, storage, and cleanup
for parallel test execution support.
"""

import threading
from typing import Any, Dict, Optional

from appium.webdriver import Remote

from config.config_reader import ConfigReader
from core.driver_factory import DriverFactory
from core.session_recovery import SessionRecoveryManager
from utils.logger import get_logger


class DriverManager:
    """Thread-safe manager for Appium WebDriver instances.

    Maintains a thread-local driver store to ensure thread safety
    during parallel test execution.
    """

    _thread_local = threading.local()
    _instance: Optional["DriverManager"] = None
    _lock = threading.Lock()

    def __new__(cls) -> "DriverManager":
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._config = ConfigReader()
        self._factory = DriverFactory(self._config)
        self._active_drivers: Dict[int, Remote] = {}
        self._logger = get_logger(__name__)

    def get_driver(self) -> Optional[Remote]:
        """Get the current thread's driver instance.

        Returns:
            The current thread's driver, or None if not initialized.
        """
        return getattr(self._thread_local, "driver", None)

    def set_driver(self, driver: Remote) -> None:
        """Set the driver for the current thread.

        Args:
            driver: Appium WebDriver instance.
        """
        self._thread_local.driver = driver
        thread_id = threading.get_ident()
        with self._lock:
            self._active_drivers[thread_id] = driver
        self._logger.debug(
            f"Driver set for thread {thread_id}: {driver.session_id}"
        )

    def create_driver(
        self, device_udid: Optional[str] = None
    ) -> Remote:
        """Create a new driver for the current thread (self-healing).

        Delegates to :meth:`DriverFactory.create_driver`, which automatically
        recovers from a lost session by cleaning up stale uiautomator2
        processes and retrying session creation once.

        Args:
            device_udid: Optional specific device UDID.

        Returns:
            New Appium WebDriver instance.
        """
        driver = self._factory.create_android_driver(device_udid)
        self.set_driver(driver)
        self._logger.info(
            f"Driver created for thread {threading.get_ident()}: "
            f"Session ID: {driver.session_id}"
        )
        return driver

    def recover_driver(
        self, device_udid: Optional[str] = None
    ) -> Remote:
        """Recover from a dead session and reconnect for the current thread.

        Called when the current thread's driver has lost its session
        (socket hang up / dead instrumentation).  Quits the dead driver,
        cleans up stale uiautomator2 processes, and creates a fresh session.

        Args:
            device_udid: Optional specific device UDID.

        Returns:
            A fresh, healthy Appium WebDriver instance (also set for the
            current thread).
        """
        old_driver = self.get_driver()
        if old_driver is not None:
            try:
                old_driver.quit()
                self._logger.info(
                    f"Quit dead driver for thread {threading.get_ident()}"
                )
            except Exception as e:
                self._logger.warning(
                    f"Quit of dead driver failed (non-fatal): {e}"
                )
        self._clear_driver()

        driver = self._factory.recover_session(
            device_udid=device_udid,
            old_driver=None,  # already quit above
        )
        self.set_driver(driver)
        self._logger.info(
            f"Driver recovered for thread {threading.get_ident()}: "
            f"Session ID: {driver.session_id}"
        )
        return driver

    def quit_driver(self) -> None:
        """Quit the current thread's driver instance."""
        driver = self.get_driver()
        if driver:
            try:
                session_id = driver.session_id
                driver.quit()
                self._logger.info(
                    f"Driver quit for thread {threading.get_ident()}: "
                    f"Session ID: {session_id}"
                )
            except Exception as e:
                self._logger.warning(
                    f"Error quitting driver for thread "
                    f"{threading.get_ident()}: {e}"
                )
            finally:
                self._clear_driver()

    def _clear_driver(self) -> None:
        """Clear the current thread's driver reference."""
        if hasattr(self._thread_local, "driver"):
            del self._thread_local.driver
        thread_id = threading.get_ident()
        with self._lock:
            self._active_drivers.pop(thread_id, None)

    def quit_all_drivers(self) -> None:
        """Quit ALL active driver instances across all threads."""
        self._logger.info(
            f"Quitting all {len(self._active_drivers)} active driver(s)"
        )
        with self._lock:
            driver_snapshots = dict(self._active_drivers)
            self._active_drivers.clear()

        for thread_id, driver in driver_snapshots.items():
            try:
                if driver:
                    driver.quit()
                    self._logger.debug(
                        f"Driver quit for thread {thread_id}: "
                        f"Session ID: {driver.session_id}"
                    )
            except Exception as e:
                self._logger.warning(
                    f"Error quitting driver for thread {thread_id}: {e}"
                )

    def get_active_driver_count(self) -> int:
        """Get the number of active driver instances.

        Returns:
            Count of active driver sessions.
        """
        return len(self._active_drivers)

    def is_driver_active(self) -> bool:
        """Check if the current thread has a LIVE driver session.

        Uses a cheap liveness probe (``current_package`` round-trip) instead
        of ``current_url`` (which can succeed against a dead Appium session
        because it is served from cached capabilities).  A dead session
        (socket hang up / invalid session id) returns False.

        Returns:
            True if an active, responsive driver exists.
        """
        driver = self.get_driver()
        if driver is None:
            return False
        return SessionRecoveryManager.is_session_alive(driver)

    def switch_to_context(self, context: str) -> None:
        """Switch the current thread's driver to a specific context.

        Args:
            context: The context to switch to (e.g., 'NATIVE_APP', 'WEBVIEW').
        """
        driver = self.get_driver()
        if driver:
            available_contexts = driver.contexts
            if context in available_contexts:
                driver.switch_to.context(context)
                self._logger.debug(f"Switched to context: {context}")
            else:
                self._logger.warning(
                    f"Context '{context}' not available. "
                    f"Available: {available_contexts}"
                )
