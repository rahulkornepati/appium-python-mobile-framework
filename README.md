# 🏗️ Mobile Automation Framework

Enterprise-grade **mobile test automation framework** built with **Appium 2.x**, **PyTest**, and the **Page Object Model (POM)**, targeting the **Sauce Labs Demo Android app**. It ships with device auto-discovery, Appium server management, session-loss recovery, per-run reporting, parallel execution, and CI/CD pipelines (GitHub Actions, Jenkins, Docker).

---

## 📋 Table of Contents

- [Highlights](#-highlights)
- [Tech Stack](#-tech-stack)
- [Project Structure](#-project-structure)
- [Prerequisites](#-prerequisites)
- [Installation](#-installation)
- [Configuration](#-configuration)
- [Running Tests](#-running-tests)
- [Test Suites & Markers](#-test-suites--markers)
- [Parallel Execution](#-parallel-execution)
- [Reporting](#-reporting)
- [How the Framework Works](#-how-the-framework-works)
- [Utility Scripts](#-utility-scripts)
- [Docker](#-docker)
- [CI/CD](#-cicd)
- [Writing Tests](#-writing-tests)
- [Best Practices](#-best-practices)
- [Troubleshooting](#-troubleshooting)
- [Common Commands](#-common-commands)

---

## ✨ Highlights

- **Page Object Model** with reusable page classes and a `BasePage` that provides waits, taps, swipes, scrolling, and gestures
- **Zero `time.sleep()`** — explicit waits only (`WaitUtils` / Selenium Expected Conditions)
- **One-command runner** — `python run.py` validates the environment, starts Appium, detects a device, installs the APK, runs the suite, and generates reports
- **Device auto-discovery** — connected devices are detected and their capability profiles are auto-generated (`DeviceCapabilityManager`)
- **True test independence** — `TestStateManager` resets the app to a clean baseline (Products page, empty cart, portrait, network restored) after every test
- **Session-loss resilience** — dead Appium/uiautomator2 sessions are recovered once before failing, and retries are scoped to session-loss errors only (never assertion failures)
- **Data-driven testing** from YAML, JSON, and Excel
- **Multi-environment support** — `dev`, `qa`, `uat`, `production`
- **Comprehensive reporting** — per-run folder with HTML, JUnit XML, JSON summary, failed-test list, environment metadata, and failure screenshots
- **Parallel execution** with pytest-xdist and CI/CD for GitHub Actions and Jenkins

---

## 🛠️ Tech Stack

| Category        | Technology                                        |
|-----------------|---------------------------------------------------|
| Language        | Python 3.11+                                      |
| Test Framework  | PyTest 7.x                                         |
| Mobile Automation | Appium 2.x + UiAutomator2 driver                 |
| Design Pattern  | Page Object Model                                  |
| Reporting       | pytest-html, JUnit XML, Allure, JSON summary       |
| Parallel Execution | pytest-xdist                                    |
| Retry           | pytest-rerunfailures (session-loss only)           |
| Data Files      | YAML, JSON, Excel (openpyxl)                       |
| Configuration   | PyYAML, python-dotenv                              |
| Logging         | Python logging (`RotatingFileHandler`)             |
| CI/CD           | GitHub Actions, Jenkins                            |
| Containerization | Docker, docker-compose                            |

---

## 📁 Project Structure

```
MobileAutomationFramework/
├── run.py                        # Single-command test runner (recommended entry point)
├── conftest.py                   # PyTest hooks: env, device detection, Appium, reporting
├── pytest.ini                    # Markers, retry policy, logging
├── requirements.txt              # Python dependencies
├── .env.template                 # Environment variable template
├── config/
│   ├── config_reader.py          # Singleton config reader (YAML + env overrides)
│   ├── environment/
│   │   ├── config.yaml           # Base configuration
│   │   ├── dev.yaml              # Environment overrides
│   │   ├── qa.yaml
│   │   ├── uat.yaml
│   │   └── production.yaml
│   └── capabilities/
│       ├── android_capabilities.py   # Android capability builder
│       └── devices/                  # Auto-generated per-device profiles (<udid>.json)
├── core/                         # Framework engine
│   ├── base_page.py              # Base page: waits, scroll, swipe, tap, gestures
│   ├── base_test.py              # Base test: driver setup/teardown, data helpers
│   ├── driver_factory.py         # Driver + capability creation
│   ├── driver_manager.py         # Thread-safe driver lifecycle
│   ├── device_discovery_service.py  # Device discovery + DeviceCapabilityManager
│   ├── device_manager.py         # Device registry/selection
│   ├── capability_manager.py     # Capability building
│   ├── capability_cache.py       # Per-device capability caching
│   ├── appium_server_manager.py  # Start/stop Appium server
│   ├── adb_utility.py            # ADB wrapper
│   ├── app_installer.py          # APK install orchestration (once per device)
│   ├── apk_installer.py          # APK install via ADB
│   ├── installation_cache.py     # Skips reinstalls on repeat runs
│   ├── environment_manager.py    # Environment reports
│   ├── environment_validator.py  # Validates Node/Java/Android SDK/ADB/Appium
│   ├── locator_manager.py        # Locator resolution with fallbacks
│   ├── permission_handler.py     # Runtime permission grants
│   ├── report_manager.py         # Per-run report artifacts
│   ├── screenshot_manager.py     # Screenshot capture
│   ├── session_recovery.py       # Dead-session detection + reconnect
│   └── state_manager.py          # TestStateManager: clean-state reset
├── pages/                        # Page objects for the Sauce Labs app
│   ├── login_page.py
│   ├── products_page.py
│   ├── menu_page.py
│   ├── cart_page.py
│   ├── checkout_page.py
│   ├── checkout_overview_page.py
│   ├── checkout_complete_page.py
│   └── search_page.py
├── tests/
│   ├── test_login.py             # UI tests per feature
│   ├── test_products.py
│   ├── test_cart.py
│   ├── test_checkout.py
│   ├── test_complete_order.py
│   ├── test_logout.py
│   ├── test_navigation.py
│   ├── test_error_handling.py
│   ├── test_session.py
│   ├── test_search.py
│   ├── test_apk_installer.py     # Unit tests
│   ├── test_device_capability_manager.py
│   └── core/                     # Unit tests for framework internals
│       ├── test_environment_manager.py
│       ├── test_session_recovery.py
│       └── test_state_manager.py
├── utils/                        # Reusable utilities
│   ├── logger.py                 # Centralized logging
│   ├── yaml_reader.py / json_reader.py / excel_reader.py
│   ├── wait_utils.py             # Explicit wait helpers
│   ├── screenshot_utils.py / tap_utils.py / swipe_utils.py
│   ├── scroll_utils.py / gesture_utils.py / retry_utility.py
├── helpers/                      # High-level helpers
│   ├── data_helper.py            # Unified YAML/JSON/Excel data access
│   ├── device_helper.py          # Device operations
│   └── assertion_helper.py       # Reusable assertions
├── listeners/                    # PyTest plugins
│   ├── test_listener.py          # START/END logging, failure screenshots
│   └── allure_listener.py        # Allure integration
├── fixtures/
│   └── app_fixtures.py           # Reusable PyTest fixtures
├── constants/
│   └── app_constants.py          # Timeouts, strings, error messages
├── resources/
│   ├── yaml/                     # users.yaml, products.yaml, checkout.yaml, devices.yaml
│   ├── json/                     # test_data.json
│   └── excel/                    # Excel test data (optional)
├── scripts/                      # Setup & utility scripts (see below)
├── apps/                         # APK files (git-ignored)
├── reports/                      # Per-run reports: reports/<run_id>/
├── logs/                         # Execution logs
├── .github/workflows/mobile.yml  # GitHub Actions pipeline
├── Dockerfile                    # Multi-stage Docker image
├── docker-compose.yml            # Appium + emulator + test-runner + Allure
└── Jenkinsfile                   # Jenkins declarative pipeline
```

---

## 📋 Prerequisites

- **Python 3.11+**
- **Java 17** (JDK)
- **Android SDK** (platform-tools, build-tools) — `ANDROID_HOME` / `ANDROID_SDK_ROOT`
- **Node.js 18+** and **Appium 2.x** (`npm install -g appium`)
- **UiAutomator2 driver** (`appium driver install uiautomator2`)
- **Android emulator OR a real device** with USB debugging enabled
- **Sauce Labs Demo APK** (place in `apps/`)

---

## 🔧 Installation

### 1. Clone & create a virtual environment

```bash
git clone <repository-url>
cd MobileAutomationFramework
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
```

### 2. Install dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Install Appium & the UiAutomator2 driver

```bash
npm install -g appium
appium driver install uiautomator2
```

### 4. Add the APK

Place the Sauce Labs Demo APK at `apps/sauce-labs-demo.apk`.

### 5. Configure the environment

```bash
cp .env.template .env             # Windows: copy .env.template .env
```

Set `ANDROID_HOME` (and optionally `JAVA_HOME`) in your shell or via the provided scripts:

```bash
python scripts/setup_env.py --check    # Inspect what's missing
python scripts/verify_env.py           # Verify all dependencies
```

---

## ⚙️ Configuration

### Environment Variables

| Variable            | Description                                   | Default                  |
|---------------------|-----------------------------------------------|--------------------------|
| `TEST_ENV`          | Environment: `dev`, `qa`, `uat`, `production` | `qa`                     |
| `APPIUM_URL`        | Appium server URL                             | `http://localhost:4723`  |
| `DEVICE_UDID`       | Device UDID (auto-detected if empty)          | *(auto)*                 |
| `APP_PATH`          | Path to the APK                               | `apps/sauce-labs-demo.apk` |
| `ANDROID_HOME`      | Android SDK root                              | *(system)*               |
| `JAVA_HOME`         | JDK home                                      | *(system)*               |

> `ConfigReader` loads `config/environment/config.yaml`, overlays the active
> environment file (`qa.yaml`, `dev.yaml`, …), then lets environment variables
> override anything.

### Important Config Notes (`config/environment/config.yaml`)

- `device.no_reset: true` and `device.full_reset: false` are **required** on
  Realme/Oppo ColorOS devices — otherwise `pm clear` / uninstall+reinstall
  fail with `SecurityException`, and installs take 90s+.
- Appium server is started automatically by `conftest.py` / `run.py` unless you pass `--no-appium`.
- Device capability profiles are auto-generated under `config/capabilities/devices/<udid>.json`; delete a profile to force re-discovery.

---

## 🚀 Running Tests

### Recommended: the runner

```bash
python run.py                          # Smoke suite on qa env (default)
python run.py --tests regression       # Regression suite
python run.py --tests all              # Everything
python run.py --env uat                # Switch environment
python run.py --udid <UDID>            # Target a specific device
python run.py --parallel --workers 4   # Parallel execution
python run.py --validate-only          # Validate the environment only
python run.py --validate               # Validate, then run tests
python run.py --no-appium              # Use an externally running Appium
python run.py --pytest-args "-k search --reruns 2"   # Pass extra pytest args
```

The runner automatically: validates the environment → starts Appium → detects a
device → installs the APK → builds a timestamped report folder → executes PyTest.

### Direct PyTest

```bash
pytest tests/ -v                      # Run everything
pytest tests/ --env qa --udid <UDID>  # Env + device
pytest tests/ -m smoke -v             # Marker-based
pytest tests/test_login.py -v         # Single file
pytest tests/test_login.py::TestLogin::test_login_with_valid_credentials -v
```

**PyTest CLI options** (defined in `conftest.py`):

| Option                    | Description                                     |
|---------------------------|-------------------------------------------------|
| `--env`                   | Environment (default `qa`)                      |
| `--udid`                  | Target device UDID (auto-detected if omitted)   |
| `--apk`                   | Override APK path                               |
| `--report-run-id`         | Custom report folder name                       |
| `--report-retention-days` | Delete report dirs older than N days (default 30) |
| `--validate-env`          | Validate environment before running             |
| `--no-appium`             | Skip automatic Appium server management         |

---

## 🧪 Test Suites & Markers

Markers are registered in `pytest.ini`. Tests are auto-sorted to run
**smoke → sanity → regression** first.

| Marker        | Purpose                                   |
|---------------|-------------------------------------------|
| `smoke`       | Critical-path tests (login → cart → checkout) |
| `sanity`      | Quick post-deploy validation              |
| `regression`  | Full regression coverage                  |
| `login`       | Login feature                             |
| `product`     | Product listing & details                 |
| `cart`        | Cart operations                           |
| `checkout`    | Checkout flows                            |
| `navigation`  | Menu / navigation drawer                  |
| `error`       | Error handling                            |
| `data_driven` | Data-driven cases                         |
| `session`     | Session & app lifecycle                   |
| `search`      | Search functionality                      |

```bash
pytest tests/ -m "smoke" -v
pytest tests/ -m "regression and not smoke" -v
pytest tests/ -m "login or cart" -v
```

### Retry policy

`pytest.ini` enables `--reruns=1` scoped **only** to session-loss signals
(`socket hang up`, `ECONNRESET`, dead uiautomator2 instrumentation, invalid
session, …). Assertion failures and visibility timeouts are **never** retried,
so real bugs surface immediately.

---

## ⚡ Parallel Execution

```bash
pytest tests/ -n auto -v              # One worker per CPU
pytest tests/ -n 4 -v                 # 4 workers
pytest tests/ -m regression -n 4 --dist loadscope -v
python run.py --parallel --workers 4
```

Thread-safety is handled by `DriverManager` (one driver per worker), and each
test resets the app state to a clean baseline via `TestStateManager`, so tests
are independent and order-free.

---

## 📊 Reporting

Every run gets its own folder: `reports/<run_id>/` (e.g. `reports/20260801_203814/`).

| Artifact                   | Description                                  |
|----------------------------|----------------------------------------------|
| `report.html`              | Self-contained pytest-html report            |
| `junit.xml`                | JUnit XML (CI consumption)                   |
| `summary.json`             | Machine-readable run summary                 |
| `.results_<worker>.jsonl`  | One JSON line per test result                |
| `failed_tests.txt`         | Node IDs of failed tests                     |
| `environment.properties`   | Env metadata (env, device, platform, …)      |
| `execution.log`            | Structured execution log                     |
| `screenshots/`             | Failure screenshots (via TestListener)       |
| `environment_validation.txt` | Environment validation report              |

Old runs older than `--report-retention-days` (default 30) are cleaned up automatically.

### Allure

```bash
pytest tests/ --alluredir=reports/allure/results -v
allure generate reports/allure/results -o reports/allure/report --clean
allure open reports/allure/report
```

---

## 🔧 How the Framework Works

1. **`conftest.py` `pytest_configure`** — resolves a timestamped `run_id`,
   initializes `ReportManager`, validates the environment (optional), starts
   Appium (unless `--no-appium`), and **auto-detects a connected device** when
   no `--udid`/`DEVICE_UDID` is given, exporting it for the driver factory.
2. **`BaseTest.test_setup`** — creates the driver with self-healing: if the
   session is dead at startup, `SessionRecoveryManager` reconnects once.
3. **`TestStateManager` teardown** — resets the app to the Products page with
   an empty cart, portrait orientation, and restored network so the next test
   starts clean. If the session died mid-test, the reset is skipped to prevent
   cascading failures.
4. **`ReportManager`** — writes all report artifacts and prunes old runs.

---

## 🛠️ Utility Scripts

| Script                        | Purpose                                        |
|-------------------------------|------------------------------------------------|
| `python scripts/setup_env.py` | Detect / download / install missing dependencies |
| `python scripts/detect_device.py` | Detect devices and generate capability configs (`--generate`, `--json`, `--watch`) |
| `python scripts/verify_env.py`    | Verify all framework dependencies            |
| `scripts/configure_env.bat`    | Set system/user environment variables (Windows) |
| `scripts/install_all.bat`      | One-click Windows environment installer       |
| `scripts/install_apk.bat`      | Install the APK on a device (Windows)         |
| `scripts/install_appium_drivers.bat` | Install Appium 2.x + UiAutomator2 (Windows) |
| `scripts/setup_env_vars.bat`   | Set JAVA_HOME / ANDROID_HOME (Windows)        |
| `scripts/start_appium.ps1`     | Start Appium using system env vars (Windows)  |

---

## 🐳 Docker

### Build & run with docker-compose

```bash
docker-compose up -d                      # Appium + emulator + selenium-grid + test-runner + Allure
docker-compose run test-runner            # Run smoke tests
docker-compose run test-runner python -m pytest tests/ -m "regression"
# Allure report: http://localhost:5050 · Emulator VNC: http://localhost:6080
docker-compose down
```

### Standalone image

```bash
docker build -t mobile-automation-framework .
docker run --rm \
  -e APPIUM_URL=http://host.docker.internal:4723 \
  -e DEVICE_UDID=emulator-5554 \
  -v $(pwd)/apps:/app/apps \
  mobile-automation-framework
```

---

## 🔄 CI/CD

### GitHub Actions (`.github/workflows/mobile.yml`)

Triggered on push/PR to `main`/`develop`, manual dispatch (env, suite, workers),
and a weekday 6 AM schedule. Stages: lint/format check → Android SDK + emulator
setup → Appium install → APK install → parallel test run → Allure report →
artifact upload.

### Jenkins (`Jenkinsfile`)

Parameterized pipeline (`TEST_ENV`, `DEVICE_UDID`, `APK_PATH`, `TEST_SUITE`,
`PARALLEL_WORKERS`) with venv setup, Appium/emulator startup, test execution,
HTML + Allure publishing, and workspace cleanup.

---

## ✍️ Writing Tests

Inherit from `BaseTest` and use the page objects:

```python
import pytest
from core.base_test import BaseTest
from pages.login_page import LoginPage
from pages.products_page import ProductsPage


@pytest.mark.smoke
@pytest.mark.login
class TestLogin(BaseTest):
    """Login functionality tests."""

    def test_login_with_valid_credentials(self):
        # Arrange
        login_page = LoginPage(self.driver)
        products_page = ProductsPage(self.driver)
        user = self.get_user_data("standard")   # from resources/yaml/users.yaml

        # Act
        login_page.login(user["username"], user["password"])

        # Assert
        products_page.assert_products_page_displayed()
```

### Data helpers (available on `BaseTest`)

| Method                            | Source                        |
|-----------------------------------|-------------------------------|
| `get_user_data("standard")`       | `resources/yaml/users.yaml`   |
| `get_invalid_user_data(0)`        | `resources/yaml/users.yaml`   |
| `get_product_data(0)`             | `resources/yaml/products.yaml`|
| `get_checkout_data("valid", 0)`   | `resources/yaml/checkout.yaml`|

`DataHelper` (`helpers/data_helper.py`) provides the same access plus JSON and
Excel lookups (`get_json_login_data()`, `get_excel_data(file, sheet)`, …).

### Custom setup hook

Override `_after_setup()` in your test class to run steps (e.g. login) before
every test method.

---

## ✅ Best Practices

- **Page objects only** — tests never touch raw locators
- **Explicit waits** — never `time.sleep()`
- **No hardcoded data** — YAML/JSON/Excel via `DataHelper` / `BaseTest`
- **Test independence** — rely on `TestStateManager` reset; never assume order
- **Self-contained tests** — arrange/act/assert, one concept per test
- **Markers** — tag every test with its feature + level (`smoke`/`sanity`/`regression`)
- **Keep locators in the page class**, ideally with fallbacks via `LocatorManager`
- **Type hints & docstrings** on new code

---

## 🔍 Troubleshooting

| Issue                       | Solution                                          |
|-----------------------------|---------------------------------------------------|
| `ADB not found`             | Set `ANDROID_HOME` / `ANDROID_SDK_ROOT`           |
| Appium connection refused   | Ensure Appium is running on port 4723, or use `--no-appium` |
| `No devices found`          | Connect a device / start an emulator; `adb devices` |
| Element not found           | Locators may not match the app build — probe with `scripts/detect_device.py --json` or Appium Inspector |
| `SecurityException` on install/clear | Keep `no_reset: true`, `full_reset: false` (ColorOS) |
| Session dies mid-run        | Auto-recovery + session-loss-only retries handle it; check `execution.log` |
| Flaky parallel runs         | Ensure tests don't share global state; use `--dist loadscope` |
| `pip install` fails         | Use Python 3.11+ and upgrade pip first           |

```bash
python run.py --validate-only          # Pre-flight check
pytest tests/ -v --tb=long --log-cli-level=DEBUG
adb kill-server && adb start-server    # Restart ADB
```

---

## 📝 Common Commands

```bash
# Full suite / feature suites
pytest tests/ -v
pytest tests/ -m smoke -v

# With reports
pytest tests/ -m smoke -v --html=reports/html/report.html --self-contained-html
pytest tests/ -m smoke -n 2 -v --alluredir=reports/allure/results

# Runner
python run.py --tests regression --env qa --parallel --workers 2

# Environment
python scripts/setup_env.py --install
python scripts/verify_env.py
```

---

## Author

**Rahul QA/SDET**

[![GitHub](https://img.shields.io/badge/GitHub-181717?logo=github&logoColor=white)](https://github.com/rahulkornepati)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-0A66C2?logo=linkedin&logoColor=white)](https://www.linkedin.com/in/rahul-kornepati-68b012167/)
[![Email](https://img.shields.io/badge/Email-EA4335?logo=gmail&logoColor=white)](mailto:rahulkornepati@gmail.com)

---

<div align="center">

**Built with ❤️ using Python, Appium, and PyTest**

*If you find this framework useful, please ⭐ star the repository!*

[![Back to Top](https://img.shields.io/badge/⬆_Back_to_Top-8A2BE2)](#-appium-python-mobile-framework)

</div>
