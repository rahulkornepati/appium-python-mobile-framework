#!/usr/bin/env python3
"""
Enterprise Mobile Automation Framework — Single Command Runner.

Usage:
    python run.py                          # Run smoke tests (default)
    python run.py --env dev                # Run with dev environment
    python run.py --env qa --tests smoke   # Smoke tests in QA
    python run.py --tests regression       # Run regression suite
    python run.py --tests sanity           # Run sanity suite
    python run.py --tests all              # Run all tests
    python run.py --udid <device>          # Target specific device
    python run.py --no-appium              # Don't auto-manage Appium
    python run.py --validate-only          # Only validate environment
    python run.py --help                   # Show full help

The framework automatically:
  1. Validates the environment (Node.js, Java, Android SDK, ADB, etc.)
  2. Detects connected devices
  3. Starts Appium server (if not already running)
  4. Loads/generates device capability profiles
  5. Checks/installs APK (once per device)
  6. Executes tests with PyTest
  7. Generates reports (HTML, JUnit, Allure)
  8. Captures failure screenshots
  9. Stops Appium server (optional)
"""

import argparse
import os
import sys
from pathlib import Path

# Ensure the project root is on sys.path
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))

from utils.logger import get_logger


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Mobile Automation Framework Runner",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python run.py                         Run smoke tests (default)
  python run.py --tests regression      Run regression suite
  python run.py --udid <device>         Target specific device
  python run.py --env dev               Use dev environment
  python run.py --validate-only         Just validate environment
        """,
    )

    parser.add_argument(
        "--env",
        default="qa",
        choices=["dev", "qa", "uat", "production"],
        help="Test environment to use (default: qa)",
    )
    parser.add_argument(
        "--tests",
        default="smoke",
        choices=["smoke", "sanity", "regression", "all"],
        help="Test suite to run (default: smoke)",
    )
    parser.add_argument(
        "--udid",
        default="",
        help="Target device UDID (auto-detected if not specified)",
    )
    parser.add_argument(
        "--no-appium",
        action="store_true",
        help="Skip automatic Appium server management",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate environment before running tests (passes --validate-env to pytest)",
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Only validate the environment, don't run tests",
    )
    parser.add_argument(
        "--parallel",
        action="store_true",
        help="Run tests in parallel using pytest-xdist",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=2,
        help="Number of parallel workers (default: 2)",
    )
    parser.add_argument(
        "--report-run-id",
        default="",
        help="Custom report run ID (auto-generated if not specified)",
    )
    parser.add_argument(
        "--pytest-args",
        default="",
        help="Additional pytest arguments (passed through)",
    )
    return parser.parse_args()


def main() -> int:
    """Main entry point for the framework."""
    args = parse_args()
    logger = get_logger("runner")

    print("=" * 70)
    print("MOBILE AUTOMATION FRAMEWORK")
    print("=" * 70)
    print(f"  Environment:  {args.env}")
    print(f"  Test Suite:   {args.tests}")
    print(f"  Device UDID:  {args.udid or 'auto-detect'}")
    print(f"  Parallel:     {'Yes (' + str(args.workers) + ' workers)' if args.parallel else 'No'}")
    print("=" * 70)

    # ------------------------------------------------------------------
    # Step 1: Validate Environment
    # ------------------------------------------------------------------
    print("\n[1/5] Validating environment...")
    from core.environment_validator import EnvironmentValidator

    validator = EnvironmentValidator()
    is_valid, errors, warnings = validator.validate_all()
    print(validator.format_report())

    if not is_valid:
        logger.error("Environment validation FAILED. Fix the errors above and retry.")
        return 1

    if args.validate_only:
        print("\n✅ Environment validation passed. No tests run (--validate-only).")
        return 0

    # ------------------------------------------------------------------
    # Step 2: Start Appium Server (if not disabled)
    # ------------------------------------------------------------------
    if not args.no_appium:
        print("\n[2/5] Ensuring Appium server is running...")
        from core.appium_server_manager import AppiumServerManager

        appium_mgr = AppiumServerManager()
        try:
            appium_mgr.start()
            print(f"  ✅ Appium server running on {appium_mgr.get_url()}")
        except Exception as e:
            logger.error(f"Failed to start Appium server: {e}")
            print(f"\n  ❌ {e}")
            print("  Tip: Use --no-appium to skip Appium management")
            return 1
    else:
        print("\n[2/5] Skipping Appium management (--no-appium)")

    # ------------------------------------------------------------------
    # Step 3: Verify Device Connection
    # ------------------------------------------------------------------
    print("\n[3/5] Verifying device connection...")
    from core.adb_utility import ADBUtility

    adb = ADBUtility()
    devices = adb.get_connected_devices()
    online = [d for d in devices if d.get("status") == "device"]

    if not online:
        logger.error("No Android devices connected. Connect a device or start an emulator.")
        return 1

    print(f"  ✅ {len(online)} device(s) connected:")
    for d in online:
        model = d.get("model", "unknown")
        print(f"     - {d['udid']} ({model})")

    target_udid = args.udid or online[0]["udid"]
    target_device = next((d for d in online if d["udid"] == target_udid), online[0])
    print(f"  → Selected: {target_device['udid']}")

    # ------------------------------------------------------------------
    # Step 4: Build PyTest Command
    # ------------------------------------------------------------------
    print(f"\n[4/5] Building test command...")

    # Determine markers
    marker_map = {
        "smoke": "smoke",
        "sanity": "sanity",
        "regression": "regression",
        "all": "",  # no marker filter = run all
    }
    marker = marker_map.get(args.tests, "smoke")

    # Report run ID
    run_id = args.report_run_id or f"{args.tests}_{args.env}_{target_udid[:8]}"

    # Build the pytest command
    pytest_args = [
        sys.executable, "-m", "pytest", "tests/",
        f"--env={args.env}",
        f"--report-run-id={run_id}",
        "--html=reports/{run_id}/report.html".format(run_id=run_id),
        "--self-contained-html",
    ]

    if marker:
        pytest_args.extend(["-m", marker])

    if args.udid:
        pytest_args.extend(["--udid", args.udid])

    if args.parallel:
        pytest_args.extend(["-n", str(args.workers)])

    # Verbose by default
    pytest_args.append("-v")

    # Any extra pytest arguments
    if args.pytest_args:
        pytest_args.extend(args.pytest_args.split())

    cmd_str = " ".join(pytest_args)
    print(f"  Command: {cmd_str}")

    # ------------------------------------------------------------------
    # Step 5: Execute Tests
    # ------------------------------------------------------------------
    print(f"\n[5/5] Executing tests...")
    print("=" * 70)

    import subprocess

    if args.validate:
        pytest_args.append("--validate-env")

    env = os.environ.copy()
    env["TEST_ENV"] = args.env
    if args.udid:
        env["DEVICE_UDID"] = args.udid

    result = subprocess.run(pytest_args, env=env)

    print("=" * 70)

    # Optional: stop Appium
    if not args.no_appium and hasattr(appium_mgr, "stop"):
        appium_mgr.stop()

    # Return the pytest exit code
    if result.returncode == 0:
        print("\n✅ ALL TESTS PASSED")
    else:
        print(f"\n❌ TESTS FAILED (exit code: {result.returncode})")

    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
