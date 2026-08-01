"""Unit tests for SessionRecoveryManager — automatic Appium session recovery.

Covers exception classification, liveness probing, stale-process cleanup,
and recovery orchestration (reconnect + retry-once).  All tests are
device-independent (mocks only) so they run anywhere, including CI.
"""

import pytest

from selenium.common.exceptions import (
    InvalidSessionIdException,
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)

from core.session_recovery import SessionRecoveryManager


# ---------------------------------------------------------------------------
# Exception classification
# ---------------------------------------------------------------------------


class TestIsSessionLossError:
    """Classification of exceptions as session loss vs ordinary failures."""

    @pytest.mark.parametrize(
        "message",
        [
            "Could not proxy command to the remote server. Original error: socket hang up",
            "The instrumentation process cannot be initialized. Make sure the "
            "application under test does not crash",
            "The instrumentation process is not running (probably crashed)",
            "Could not proxy command to the remote server. Original error: "
            "connection refused",
            "session not created",
            "The session with id abc-123 is not valid (invalid session id)",
            "Could not proxy command to the remote server. Original error: "
            "no such session",
            "A new session could not be created",
        ],
    )
    def test_session_loss_messages(self, message: str) -> None:
        exc = WebDriverException(message)
        assert SessionRecoveryManager.is_session_loss_error(exc)

    def test_invalid_session_id_class(self) -> None:
        exc = InvalidSessionIdException("invalid session id")
        assert SessionRecoveryManager.is_session_loss_error(exc)

    @pytest.mark.parametrize(
        "exc",
        [
            AssertionError("expected 1, got 2"),
            NoSuchElementException("Unable to locate element: test-Item"),
            TimeoutException(
                "Expected condition failed: waiting for visibility of element "
                "located by By.xpath: //android.widget.TextView[@text='PRODUCTS']"
            ),
            ValueError("bad value"),
        ],
    )
    def test_non_session_loss(self, exc: BaseException) -> None:
        """Assertions / missing elements / visibility timeouts are NOT retried."""
        assert not SessionRecoveryManager.is_session_loss_error(exc)

    def test_none_type_returns_false(self) -> None:
        assert not SessionRecoveryManager.is_session_loss_error(RuntimeError("x"))


# ---------------------------------------------------------------------------
# Liveness probe
# ---------------------------------------------------------------------------


class _HealthyDriver:
    current_package = "com.swaglabsmobileapp"


class _DeadDriver:
    @property
    def current_package(self) -> str:
        raise WebDriverException("socket hang up")


class _FallingBackDriver:
    @property
    def current_package(self) -> str:
        raise WebDriverException("socket hang up")

    def get_window_size(self):
        return {"width": 1080, "height": 2340}


class TestIsSessionAlive:
    def test_none_driver(self) -> None:
        assert not SessionRecoveryManager.is_session_alive(None)

    def test_healthy_driver(self) -> None:
        assert SessionRecoveryManager.is_session_alive(_HealthyDriver())

    def test_dead_driver(self) -> None:
        assert not SessionRecoveryManager.is_session_alive(_DeadDriver())

    def test_falls_back_to_window_size(self) -> None:
        assert SessionRecoveryManager.is_session_alive(_FallingBackDriver())


# ---------------------------------------------------------------------------
# Stale-process cleanup
# ---------------------------------------------------------------------------


class _FakeADB:
    def __init__(self) -> None:
        self.shell_calls: list = []

    def shell(self, device_udid, args, timeout: int = 20):
        self.shell_calls.append((device_udid, list(args)))
        return 0, "", ""


class TestCleanupStaleSessions:
    def test_force_stops_both_uiautomator2_packages(self) -> None:
        adb = _FakeADB()
        mgr = SessionRecoveryManager(adb=adb)
        mgr.cleanup_stale_sessions("R58N51XXXXX")

        force_stopped = [args for _, args in adb.shell_calls]
        assert ["am", "force-stop", "io.appium.uiautomator2.server"] in force_stopped
        assert (
            ["am", "force-stop", "io.appium.uiautomator2.server.test"]
            in force_stopped
        )
        # Every shell call targets the requested device.
        assert all(udid == "R58N51XXXXX" for udid, _ in adb.shell_calls)

    def test_cleanup_never_raises(self) -> None:
        class _BoomADB:
            def shell(self, device_udid, args, timeout: int = 20):
                raise RuntimeError("adb unavailable")

        mgr = SessionRecoveryManager(adb=_BoomADB())
        # Should not raise even when adb is unavailable.
        mgr.cleanup_stale_sessions("R58N51XXXXX")


# ---------------------------------------------------------------------------
# Recovery orchestration
# ---------------------------------------------------------------------------


class _FakeFactory:
    def __init__(self, drivers: list) -> None:
        self._drivers = list(drivers)
        self.created = 0

    def create_driver(self, device_udid=None):
        self.created += 1
        driver = self._drivers.pop(0)
        return driver


class TestRecoverSession:
    def test_quits_old_and_creates_new(self) -> None:
        class _OldDriver:
            def __init__(self) -> None:
                self.quit_called = False

            def quit(self) -> None:
                self.quit_called = True

        old = _OldDriver()
        new = _HealthyDriver()
        factory = _FakeFactory([new])
        adb = _FakeADB()
        mgr = SessionRecoveryManager(adb=adb)

        result = mgr.recover_session(
            device_udid="R58N51XXXXX",
            create_driver=factory.create_driver,
            old_driver=old,
        )

        assert old.quit_called
        assert result is new
        assert factory.created == 1
        # Cleanup ran against the target device.
        assert all(
            udid == "R58N51XXXXX" for udid, _ in adb.shell_calls
        )

    def test_recover_without_old_driver(self) -> None:
        new = _HealthyDriver()
        factory = _FakeFactory([new])
        mgr = SessionRecoveryManager(adb=_FakeADB())

        result = mgr.recover_session(
            device_udid=None,
            create_driver=factory.create_driver,
            old_driver=None,
        )
        assert result is new
