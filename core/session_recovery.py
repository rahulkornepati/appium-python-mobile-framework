"""Session Recovery Manager — automatic Appium session self-healing.

Detects a lost/dead Appium session (``socket hang up``, dead uiautomator2
instrumentation, invalid session id, …), cleans up stale processes on the
device, and reconnects a fresh driver.  This prevents the classic cascade
where ONE dead session fails every remaining test in a run.

Responsibilities (single-purpose, SOLID):
  - ``is_session_loss_error``  → classify an exception as session loss
  - ``is_session_alive``       → cheap liveness probe of a driver
  - ``cleanup_stale_sessions`` → force-stop orphaned uiautomator2 servers
  - ``recover_session``        → quit dead driver, cleanup, create fresh one

Designed to be dependency-injectable (an ``ADBUtility`` and a callable that
creates drivers are passed in) so it is trivially unit-testable and works
with any driver factory.
"""

from __future__ import annotations

import time
from typing import Any, Callable, Optional

from selenium.common.exceptions import (
    InvalidSessionIdException,
    WebDriverException,
)

from utils.logger import get_logger

# Message fragments that identify a *lost session* rather than a normal
# test failure (assertion, missing element, visibility timeout).  These are
# matched case-insensitively against the exception message.
SESSION_LOSS_FRAGMENTS = (
    "socket hang up",
    "socket hangup",
    "session not created",
    "new session could not be created",
    "invalid session id",
    "no such session",
    "session with id",
    "instrumentation process",
    "instrumentation is not running",
    "could not be proxied",
    "connection refused",
    "connection reset",
    "econnreset",
    "not running (probably crashed)",
    "appium server",
)


class SessionRecoveryManager:
    """Detect, clean up and reconnect lost Appium sessions.

    All methods are thread-safe (no shared mutable state) and safe to call
    from parallel ``pytest-xdist`` workers on different devices.
    """

    def __init__(self, adb: Optional[Any] = None) -> None:
        self._logger = get_logger(__name__)
        # Lazy-imported ADBUtility to avoid a hard circular dependency.
        self._adb = adb

    # ------------------------------------------------------------------
    # Exception classification
    # ------------------------------------------------------------------

    @staticmethod
    def is_session_loss_error(exc: BaseException) -> bool:
        """Return True if ``exc`` indicates a lost/dead Appium session.

        Explicit ``InvalidSessionIdException`` is always session loss; other
        ``WebDriverException`` subclasses are classified by message
        fragments.  AssertionError / NoSuchElementException / TimeoutException
        for a missing element are NOT session loss and are never retried.

        Args:
            exc: The exception to classify.

        Returns:
            True if the exception represents a dead session.
        """
        if isinstance(exc, InvalidSessionIdException):
            return True

        if not isinstance(exc, WebDriverException):
            return False

        message = str(exc).lower()
        return any(fragment in message for fragment in SESSION_LOSS_FRAGMENTS)

    # ------------------------------------------------------------------
    # Liveness probe
    # ------------------------------------------------------------------

    @staticmethod
    def is_session_alive(driver: Any, timeout: int = 5) -> bool:
        """Cheap liveness probe of an Appium driver.

        A dead session raises ``WebDriverException`` on the first command
        round-trip; a healthy one answers ``current_package`` quickly.

        Args:
            driver: The Appium driver to probe (may be None).
            timeout: Seconds to allow for the probe.

        Returns:
            True if the driver responds, False otherwise.
        """
        if driver is None:
            return False
        try:
            # ``current_package`` is a property on the Appium client that
            # performs a single /appium/device/current_package round-trip.
            _ = driver.current_package
            return True
        except Exception:
            try:
                driver.get_window_size()
                return True
            except Exception:
                return False

    # ------------------------------------------------------------------
    # Device cleanup
    # ------------------------------------------------------------------

    def cleanup_stale_sessions(self, device_udid: Optional[str] = None) -> None:
        """Force-stop orphaned uiautomator2 server processes on a device.

        When a session dies abruptly (socket hang up / instrumentation
        crash) the uiautomator2 server APKs can be left running; the next
        session creation then fails with "The instrumentation process
        cannot be initialized".  Force-stopping them lets Appium start a
        clean server.

        Args:
            device_udid: Target device (None → adb's default device).
        """
        server_packages = (
            "io.appium.uiautomator2.server",
            "io.appium.uiautomator2.server.test",
        )
        adb = self._adb
        if adb is None:
            from core.adb_utility import ADBUtility

            adb = ADBUtility()

        for pkg in server_packages:
            try:
                adb.shell(device_udid, ["am", "force-stop", pkg])
                self._logger.debug(
                    f"Force-stopped stale uiautomator2 package '{pkg}'"
                )
            except Exception as exc:
                self._logger.debug(
                    f"Could not force-stop '{pkg}' (non-fatal): {exc}"
                )

        # Give the device a moment to reap the killed processes.  A fixed
        # short settle is acceptable here — it runs only during recovery.
        time.sleep(1)

    # ------------------------------------------------------------------
    # Recovery orchestration
    # ------------------------------------------------------------------

    def recover_session(
        self,
        device_udid: Optional[str],
        create_driver: Callable[..., Any],
        old_driver: Any = None,
    ) -> Any:
        """Recover from a dead session: cleanup → reconnect.

        Args:
            device_udid: Device to reconnect on.
            create_driver: Callable returning a fresh driver (e.g.
                ``factory.create_driver``).
            old_driver: The dead driver to quit (best-effort).

        Returns:
            A fresh, healthy Appium driver.
        """
        self._logger.warning(
            f"Recovering Appium session for device '{device_udid or 'default'}'"
        )

        # 1. Best-effort quit of the dead driver (never raises).
        if old_driver is not None:
            try:
                old_driver.quit()
                self._logger.info("Old (dead) driver quit")
            except Exception as exc:
                self._logger.debug(f"Quit of old driver failed (non-fatal): {exc}")

        # 2. Clean up stale uiautomator2 processes.
        try:
            self.cleanup_stale_sessions(device_udid)
        except Exception as exc:
            self._logger.warning(f"Session cleanup failed (continuing): {exc}")

        # 3. Create a fresh session.
        driver = create_driver(device_udid=device_udid)
        self._logger.info(
            f"Session recovered — new session id: {getattr(driver, 'session_id', 'n/a')}"
        )
        return driver
