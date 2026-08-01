"""PyTest listener for test lifecycle events.

Provides hooks for test execution tracking, JSONL result recording,
failure screenshot capture, and summary generation — mirroring the
Selenium project's conftest hook structure.
"""

import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from _pytest.config import Config
from _pytest.nodes import Item
from _pytest.reports import TestReport

from core.report_manager import LOGGER_NAME, ReportManager, TestResult
from core.screenshot_manager import ScreenshotManager
from utils.logger import get_logger

# Keys used to stash the manager & logger on the config object
_MANAGER_KEY = "_mobile_report_manager"
_LOGGER_KEY = "_mobile_logger"
_ROOTS_KEY = "_mobile_roots"  # stores the root_dir so fixtures can access it


class TestListener:
    """Listener for PyTest test lifecycle events (identical hook structure)."""

    def __init__(self):
        self._logger = get_logger(__name__)

    # ── Session lifecycle ────────────────────────────────────────────────────

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionstart(self, session: Any) -> None:
        """Write environment.properties at session start."""
        report_manager = _report_manager(session.config)
        report_manager.update_environment(
            browser="android",  # placeholder; overridden if real device info is available
            platform="Android",
            automation="UiAutomator2",
        )
        report_manager.write_environment_properties()

    @pytest.hookimpl(tryfirst=True)
    def pytest_sessionfinish(self, session: Any, exitstatus: int) -> None:
        """Load JSONL records, write final artifacts."""
        report_manager = _report_manager(session.config)
        logger = _logger(session.config)

        if _is_xdist_worker(session.config):
            logger.info("Worker session finished with exit status %s", exitstatus)
            return

        report_manager.load_result_records()
        report_manager.update_environment(pytest_exit_status=str(exitstatus))
        report_manager.write_environment_properties()
        report_manager.write_failed_tests()
        report_manager.write_summary()

        logger.info("Suite finished with exit status %s", exitstatus)
        logger.info("Summary written to %s", report_manager.summary_file)

    # ── Per-test lifecycle ───────────────────────────────────────────────────

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_setup(self, item: Item) -> None:
        pass

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_teardown(self, item: Item) -> None:
        pass

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item: Item, call: Any) -> Any:
        """Record test result + capture failure screenshot (mirror pattern)."""
        outcome = yield
        report = outcome.get_result()

        # Store the report so BaseTest can access rep_call
        setattr(item, "rep_" + report.when, report)

        should_record = (
            report.when == "call"
            or (report.when == "setup" and report.failed)
        )
        if not should_record:
            return

        # Session-recovery guard: with ``--reruns`` / ``--only-rerun``
        # enabled, pytest-rerunfailures fires this hook for EVERY attempt.
        # A failed attempt that will be retried must NOT be recorded as a
        # failure (the final attempt's report is the authoritative result) —
        # otherwise one dead-session retry pollutes failed_tests.txt and the
        # summary with a failure that ultimately passed.
        #
        # IMPORTANT: the plugin increments ``item.execution_count`` before
        # every attempt, so on the FIRST attempt ``execution_count == 1``
        # even when the test will NOT be retried (e.g. an assertion failure
        # that does not match ``--only-rerun`` hard-fails immediately).
        # We therefore skip recording ONLY when BOTH:
        #   (a) this is not the final attempt, AND
        #   (b) the failure actually matches the ``--only-rerun`` regexes
        #       (i.e. the plugin will genuinely retry it) — mirroring the
        #       plugin's own ``re.search`` against ``f"{type}: {value}"``.
        try:
            reruns = item.config.getoption("--reruns", 0) or 0
        except ValueError:
            reruns = 0
        execution_count = getattr(item, "execution_count", 1)
        is_final_attempt = execution_count > reruns
        will_be_retried = False
        if report.failed and not is_final_attempt:
            try:
                only_rerun = item.config.getoption("--only_rerun") or []
                if only_rerun:
                    trace_text = report.longreprtext or ""
                    will_be_retried = any(
                        re.search(pattern, trace_text) for pattern in only_rerun
                    )
                else:
                    # No filter → the plugin retries any failure.
                    will_be_retried = True
            except ValueError:
                will_be_retried = False
        if report.failed and not is_final_attempt and will_be_retried:
            _logger(item.config).warning(
                "Attempt %d/%d failed (session-loss retry) — not recording "
                "final result",
                execution_count,
                reruns + 1,
            )
            return

        report_manager = _report_manager(item.config)
        logger = _logger(item.config)
        screenshot_path: Path | None = None

        # Capture a screenshot for ANY failed phase (call OR setup).
        # For call-phase failures we use the live driver; for setup failures
        # (e.g. driver init) the driver is None, so we fall back to an
        # ADB screencap — guaranteeing "screenshot" is never null.
        if report.failed:
            screenshot_path = _capture_failure_screenshot(item, report_manager, logger)
            if screenshot_path is not None:
                _attach_screenshot_to_html_report(item, report, screenshot_path)

        result = TestResult(
            nodeid=item.nodeid,
            outcome=report.outcome,
            duration_seconds=report.duration,
            start_time=datetime.fromtimestamp(call.start)
            .astimezone()
            .isoformat(timespec="seconds"),
            end_time=datetime.fromtimestamp(call.stop)
            .astimezone()
            .isoformat(timespec="seconds"),
            screenshot=str(screenshot_path) if screenshot_path else None,
            error=report.longreprtext if report.failed else None,
        )
        report_manager.add_result(result)
        report_manager.append_result_record(result, _worker_id(item.config))

        log_status = report.outcome.upper()
        logger.info(
            "%s | %s | duration=%.3fs",
            log_status,
            item.nodeid,
            report.duration,
        )

    @pytest.hookimpl(tryfirst=True)
    def pytest_exception_interact(self, node: Any, call: Any, report: Any) -> None:
        """Log unhandled exceptions during test execution."""
        _logger(node.config).error("Exception in %s: %s", node.name, call.excinfo)


# ── Module-level helpers ─────────────────────────────────────────────────────

def _report_manager(config: Config) -> ReportManager:
    return getattr(config, _MANAGER_KEY)


def _logger(config: Config) -> Any:
    return getattr(config, _LOGGER_KEY)


def _capture_failure_screenshot(
    item: Item, report_manager: ReportManager, logger: Any
) -> Path | None:
    """Save a PNG screenshot to the report's screenshot directory.

    Uses ScreenshotManager for enterprise-grade capture with
    automatic HTML report attachment. Falls back to an ADB screencap
    when no Appium driver exists (e.g. driver-init/setup failures),
    so a failure screenshot is ALWAYS produced when a device is online.
    """
    driver = _resolve_driver_from_item(item)

    # Resolve a device name for the screenshot filename
    # (TestName_Timestamp_DeviceName.png). Falls back gracefully.
    device_name = os.getenv("DEVICE_NAME") or os.getenv("DEVICE_MODEL") or ""
    test_name = re.sub(r"[^A-Za-z0-9_.-]+", "_", item.nodeid).strip("_")[:80]

    sm = ScreenshotManager(screenshot_dir=report_manager.screenshot_dir)

    if driver is not None:
        # Normal path: capture via the live Appium driver.
        screenshot_path = sm.capture_on_failure(
            driver=driver,
            test_name=test_name,
            device_name=device_name,
        )
        if screenshot_path:
            logger.info(
                "Failure screenshot captured via ScreenshotManager: %s",
                screenshot_path,
            )
        return screenshot_path

    # ── Fallback: no driver (setup failure) → ADB screencap ─────────────
    logger.warning(
        "No driver found for failed test: %s — falling back to ADB screencap",
        item.nodeid,
    )
    try:
        from core.adb_utility import ADBUtility

        udid = os.getenv("DEVICE_UDID", "")
        adb = ADBUtility()
        screenshot_path = adb.capture_screen(
            device_udid=udid,
            output_dir=report_manager.screenshot_dir,
            prefix=test_name,
        )
        if screenshot_path:
            logger.info("Failure screenshot captured via ADB: %s", screenshot_path)
            return Path(screenshot_path)
    except Exception as exc:
        logger.error("ADB screencap fallback failed: %s", exc)

    return None


def _resolve_driver_from_item(item: Item) -> Any:
    """Try to find the Appium driver from the test instance or fixtures.

    In this Appium framework the driver lives on the test **instance**
    (``self.driver``). For class-based tests ``pytest`` exposes the
    instance via ``item.instance`` (``item._obj`` is the bound METHOD,
    which has no ``driver`` attribute). The old code accessed
    ``item.parent.obj`` which returns the **class**, not the instance.

    Order of resolution:
      1. ``item.instance`` (the test instance) → ``self.driver``  ← MOST LIKELY
      2. ``item._obj.__self__`` (bound method's instance) → ``self.driver``
      3. ``item._obj`` (plain function object, rare) → ``self.driver``
      4. ``item.cls`` (the test class) → class-level driver attribute
      5. ``item.funcargs`` for WebDriver-like objects
    """
    logger = get_logger(__name__)

    # 1. ``item.instance`` is pytest's canonical accessor for the test
    #    instance (``item._obj`` is the bound METHOD for class-based tests,
    #    which has no ``driver`` attribute — that's why this must come first).
    test_instance = getattr(item, "instance", None)
    if test_instance is not None:
        driver = getattr(test_instance, "driver", None)
        if driver is not None and hasattr(driver, "save_screenshot"):
            logger.debug("Found driver via item.instance.driver")
            return driver

    # 1b. Fallback: bound method exposes the instance via ``__self__``.
    bound = getattr(item, "_obj", None)
    self_obj = getattr(bound, "__self__", None)
    if self_obj is not None:
        driver = getattr(self_obj, "driver", None)
        if driver is not None and hasattr(driver, "save_screenshot"):
            logger.debug("Found driver via item._obj.__self__.driver")
            return driver

    # 1c. Last instance check: plain function object (rare).
    if bound is not None:
        driver = getattr(bound, "driver", None)
        if driver is not None and hasattr(driver, "save_screenshot"):
            logger.debug("Found driver via item._obj.driver")
            return driver

    # 2. Check class-level attribute (some frameworks set driver on the class)
    test_class = item.cls
    if test_class is not None:
        driver = getattr(test_class, "driver", None)
        if driver is not None and hasattr(driver, "save_screenshot"):
            logger.debug("Found driver via item.cls.driver")
            return driver

    # 3. Fallback: scan funcargs for something that looks like a WebDriver
    for value in item.funcargs.values():
        if hasattr(value, "save_screenshot"):
            logger.debug("Found driver via funcargs")
            return value

    logger.warning("No driver found for failed test: %s", item.nodeid)
    return None


def _attach_screenshot_to_html_report(
    item: Item, report: TestReport, screenshot_path: Path
) -> None:
    """Attach the screenshot to the pytest-html report extras.

    Uses a relative path from the report to the screenshot
    to ensure links work even when reports are moved.
    """
    html_plugin = item.config.pluginmanager.getplugin("html")
    if html_plugin is None:
        return

    extras = getattr(report, "extras", [])

    # Use relative path from report directory
    report_manager = _report_manager(item.config)
    report_dir = report_manager.report_dir if report_manager else None
    if report_dir:
        try:
            rel_path = Path(screenshot_path).relative_to(report_dir)
            image_path = str(rel_path.as_posix())
        except ValueError:
            image_path = str(screenshot_path)
    else:
        image_path = str(screenshot_path)

    extras.append(
        html_plugin.extras.image(image_path, name="Failure Screenshot")
    )

    # Add device metadata as text extras
    if report_manager:
        env = report_manager.environment
        for key in ["device_udid", "platform_version", "device:model", "device:manufacturer"]:
            val = env.get(key, "")
            if val:
                extras.append(html_plugin.extras.text(f"{key}: {val}"))

    report.extras = extras


def _worker_id(config: Config) -> str:
    """Return ``gw0`` / ``gw1`` / … for xdist workers, or ``master``."""
    worker_input = getattr(config, "workerinput", None)
    if worker_input:
        return worker_input.get("workerid", "worker")
    return "master"


def _is_xdist_worker(config: Config) -> bool:
    return hasattr(config, "workerinput")


# ── Plugin instance ──────────────────────────────────────────────────────────

test_listener = TestListener()


def pytest_configure(config: Config) -> None:
    """Register the listener plugin with PyTest's plugin manager."""
    config.pluginmanager.register(test_listener, "test_listener")
