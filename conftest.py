"""
Root conftest.py for the Mobile Automation Framework.

Mirrors the Selenium project's conftest hook structure:
  - pytest_configure        → init ReportManager with run_id, configure paths
  - pytest_sessionstart     → write environment.properties
  - pytest_sessionfinish    → write final artifacts
  - pytest_runtest_logstart / pytest_runtest_logfinish  → START / END log lines

Fixtures:
  - session_setup           → sets TEST_ENV from --env
  - logger / driver_manager / report_manager
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from core.report_manager import LOGGER_NAME, ReportManager
from core.driver_manager import DriverManager
from core.appium_server_manager import AppiumServerManager
from core.environment_validator import EnvironmentValidator
from listeners.test_listener import (
    _LOGGER_KEY,
    _MANAGER_KEY,
    pytest_configure as listener_config,
)
from utils.logger import Logger

# ── Hooks ────────────────────────────────────────────────────────────────────


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--env",
        action="store",
        default="qa",
        help="Environment to run tests against (dev, qa, uat, production)",
    )
    parser.addoption(
        "--udid",
        action="store",
        default="",
        help="Device UDID to run tests on",
    )
    parser.addoption(
        "--apk",
        action="store",
        default="",
        help="Path to the APK file",
    )
    parser.addoption(
        "--report-run-id",
        action="store",
        default=None,
        help="Existing or new timestamped report folder name",
    )
    parser.addoption(
        "--report-retention-days",
        action="store",
        default=30,
        type=int,
    )
    parser.addoption(
        "--validate-env",
        action="store_true",
        default=False,
        help="Validate environment before running tests",
    )
    parser.addoption(
        "--no-appium",
        action="store_true",
        default=False,
        help="Skip automatic Appium server management",
    )


def pytest_configure(config: pytest.Config) -> None:
    """Initialize the ReportManager and configure HTML/JUnit paths."""
    # ── Resolve run_id ───────────────────────────────────────────────────
    run_id = (
        config.getoption("--report-run-id")
        or os.getenv("PYTEST_REPORT_RUN_ID")
        or ReportManager.timestamped_run_id()
    )
    os.environ["PYTEST_REPORT_RUN_ID"] = run_id

    root_dir = Path(__file__).resolve().parent
    report_manager = ReportManager(
        root_dir=root_dir,
        run_id=run_id,
        retention_days=config.getoption("--report-retention-days"),
    )
    report_manager.cleanup_old_reports()
    logger = report_manager.configure_logging()

    # ── Point pytest-html to our timestamped directory ───────────────────
    config.option.htmlpath = str(report_manager.html_report)
    config.option.self_contained_html = True
    if hasattr(config.option, "xmlpath"):
        config.option.xmlpath = str(report_manager.junit_report)

    # ── Set environment variable for tests to use ────────────────────────
    env = config.getoption("--env")
    os.environ["TEST_ENV"] = env
    config.test_env = env

    udid = config.getoption("--udid")
    if udid:
        os.environ["DEVICE_UDID"] = udid

    apk = config.getoption("--apk")
    if apk:
        os.environ["APP_PATH"] = apk

    # ── Environment validation (optional) ───────────────────────────────
    if config.getoption("--validate-env"):
        logger.info("Validating environment...")
        validator = EnvironmentValidator()
        is_valid, errors, warnings = validator.validate_all()
        print(validator.format_report())
        if not is_valid:
            raise RuntimeError(
                "Environment validation failed. Fix errors above and retry."
            )
        logger.info("Environment validation passed")

    # ── Start Appium server (unless disabled) ───────────────────────────
    if not config.getoption("--no-appium"):
        try:
            appium_mgr = AppiumServerManager()
            appium_mgr.start()
            logger.info(
                "Appium server is running on %s:%s",
                appium_mgr.host,
                appium_mgr.get_port(),
            )
            setattr(config, "_appium_manager", appium_mgr)
        except Exception as e:
            logger.warning("Could not start Appium server: %s", e)
            logger.warning("Tests will fail if Appium is not running externally")

    # ── Generate Environment Validation Report (Task 3) ────────────────
    try:
        from core.environment_manager import EnvironmentManager

        env_report_path = report_manager.report_dir / "environment_validation.txt"
        EnvironmentManager.write_validation_report(env_report_path)
        logger.info(
            "Environment validation report written to %s", env_report_path
        )
    except Exception as exc:
        logger.warning("Could not generate environment validation report: %s", exc)

    # ── Automatic device detection (Task 2/4 — single `pytest` command) ─
    # If no UDID was provided via --udid / DEVICE_UDID, auto-detect the first
    # online device and export it so BaseTest._init_driver picks it up.
    udid_option = config.getoption("--udid") or os.getenv("DEVICE_UDID", "")
    if not udid_option:
        try:
            from core.device_discovery_service import DeviceDiscoveryService

            discovery = DeviceDiscoveryService()
            try:
                selected = discovery.select_device(None)
                detected_udid = selected.get("udid", "")
                detected_model = selected.get("model", "")
                if detected_udid:
                    os.environ["DEVICE_UDID"] = detected_udid
                    if detected_model:
                        os.environ["DEVICE_NAME"] = detected_model
                    logger.info(
                        "Auto-detected device: %s (UDID %s)",
                        detected_model or "unknown",
                        detected_udid,
                    )
            except Exception as exc:
                logger.warning(
                    "No device auto-detected at configure time: %s", exc
                )
        except Exception as exc:
            logger.warning("DeviceDiscoveryService unavailable: %s", exc)
    else:
        if not os.environ.get("DEVICE_UDID"):
            os.environ["DEVICE_UDID"] = udid_option

    # ── Point screenshots to the current execution folder (Task 6) ─────
    os.environ["PYTEST_SCREENSHOT_DIR"] = str(report_manager.screenshot_dir)

    # ── Register the listener plugin ─────────────────────────────────────
    listener_config(config)

    # ── Stash manager & logger for hook helpers ──────────────────────────
    setattr(config, _MANAGER_KEY, report_manager)
    setattr(config, _LOGGER_KEY, logger)
    # root_dir is available via report_manager.root_dir if needed

    # ── Create required directories ──────────────────────────────────────
    # NOTE: per-run screenshots live under <run_id>/screenshots (already
    # created by ReportManager). The shared reports/screenshots is kept only
    # for backward compatibility with standalone utilities.
    for d in ["reports/allure/results", "logs"]:
        os.makedirs(d, exist_ok=True)

    logger.info("Report directory initialized: %s", report_manager.report_dir)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Write environment.properties early so consumers can read it during the run."""
    report_manager = _report_manager(session.config)
    report_manager.update_environment(
        env=os.getenv("TEST_ENV", "qa"),
        device_udid=os.getenv("DEVICE_UDID", ""),
        platform="Android",
    )
    report_manager.write_environment_properties()


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Final summary logging."""
    logger = _logger(session.config)
    logger.info("Session finished with exit status %s", exitstatus)


def pytest_runtest_logstart(nodeid: str, location: tuple[str, int | None, str]) -> None:
    """Log START lines (matching Selenium format)."""
    _logging_logger().info("START | %s", nodeid)


def pytest_runtest_logfinish(nodeid: str, location: tuple[str, int | None, str]) -> None:
    """Log END lines (matching Selenium format)."""
    _logging_logger().info("END   | %s", nodeid)


# ── Fixtures ─────────────────────────────────────────────────────────────────


@pytest.fixture(scope="session", autouse=True)
def session_setup(request: pytest.FixtureRequest) -> None:
    """Ensure environment variables are set from CLI options."""
    yield


@pytest.fixture(scope="function")
def logger() -> Any:
    return Logger.get_logger(__name__)


@pytest.fixture(scope="function")
def driver_manager() -> DriverManager:
    return DriverManager()


@pytest.fixture(scope="session")
def report_manager(request: pytest.FixtureRequest) -> ReportManager:
    return _report_manager(request.config)


@pytest.fixture(autouse=True)
def test_timestamp(request: pytest.FixtureRequest) -> None:
    request.node.start_time = datetime.now()
    yield


# ── Item sorting ─────────────────────────────────────────────────────────────


def pytest_collection_modifyitems(config: pytest.Config, items: list) -> None:
    """Run smoke → sanity → regression first."""

    def _priority(item: Any) -> int:
        markers = {m.name for m in item.own_markers}
        if "smoke" in markers:
            return 0
        if "sanity" in markers:
            return 1
        if "regression" in markers:
            return 2
        return 3

    items.sort(key=_priority)


# ── Internal helpers ─────────────────────────────────────────────────────────


def _report_manager(config: pytest.Config) -> ReportManager:
    return getattr(config, _MANAGER_KEY)


def _logger(config: pytest.Config) -> Any:
    return getattr(config, _LOGGER_KEY)


def _logging_logger():
    """Return the root logger for the mobile_framework name."""
    return __import__("logging").getLogger(LOGGER_NAME)
