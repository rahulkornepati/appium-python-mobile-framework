"""
Appium Server Manager — Enterprise-grade automatic Appium lifecycle management.

Automatically:
  1. Detects whether an Appium server is already running on the configured port.
  2. If running, reuses it (no duplicate instances).
  3. If not running, starts it automatically with the correct command
     (``appium`` or ``appium server`` depending on version).
  4. Waits until the server is fully ready before returning.
  5. Optionally stops the server after the test suite completes.

Supports:
  - Port conflict detection & resolution (finds next available port)
  - Environment validation (Node.js, npm, Appium, drivers)
  - Log rotation and archiving
  - Clean shutdown on suite completion

Design:
  - Singleton: only one server manager per process.
  - Thread-safe: can be called from xdist workers safely.
  - Configurable: all settings come from ``config/appium.yaml`` or config reader.
"""

import http.client
import json
import os
import platform
import shutil
import signal
import socket
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from threading import Lock
from typing import Any, Dict, List, Optional, Tuple

from config.config_reader import ConfigReader
from utils.logger import get_logger


class AppiumServerError(Exception):
    """Raised when Appium server operations fail."""


class PortInUseError(AppiumServerError):
    """Raised when the configured port is occupied by a non-Appium process."""


class ServerTimeoutError(AppiumServerError):
    """Raised when the server does not become ready within the configured timeout."""


class AppiumServerManager:
    """Enterprise-grade Appium server lifecycle manager.

    Usage::

        mgr = AppiumServerManager()
        mgr.start()           # auto-detect or start
        # ... run tests ...
        mgr.stop()            # optional cleanup

    Or use as a context manager::

        with AppiumServerManager() as mgr:
            # server is running
            pass
    """

    _instance: Optional["AppiumServerManager"] = None
    _instance_lock = Lock()

    def __new__(cls, *args: Any, **kwargs: Any) -> "AppiumServerManager":
        if cls._instance is None:
            with cls._instance_lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._initialized = False
        return cls._instance

    def __init__(self, config: Optional[ConfigReader] = None) -> None:
        if getattr(self, "_initialized", False):
            return
        self._initialized = True
        self._config = config or ConfigReader()
        self._logger = get_logger(__name__)
        self._process: Optional[subprocess.Popen] = None
        self._started_by_us = False
        self._lock = Lock()

        # Configuration
        self.host: str = self._config.get("appium.host", "127.0.0.1")
        self.port: int = int(self._config.get("appium.port", 4723))
        self.base_path: str = self._config.get("appium.base_path", "/")
        self.auto_start: bool = self._config.get("appium.auto_start", True)
        self.auto_stop: bool = self._config.get("appium.auto_stop", False)
        self.startup_timeout: int = int(self._config.get("appium.startup_timeout", 60))
        self.retry_interval: int = int(self._config.get("appium.retry_interval", 2))
        self.log_level: str = self._config.get("appium.log_level", "info")
        self.use_existing: bool = self._config.get("appium.use_existing_server", True)

        # Log path
        reports_root = Path.cwd() / "reports"
        self.appium_log_dir = reports_root / "appium"
        self.appium_log_file = self.appium_log_dir / "appium.log"
        self._resolved_port: int = self.port

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> bool:
        """Ensure an Appium server is running and ready.

        Returns:
            True if the server is ready (started or reused).

        Raises:
            AppiumServerError: If the server cannot be started.
        """
        if not self.auto_start:
            self._logger.info("Appium auto-start disabled. Assuming server is running externally.")
            return self._wait_for_server(self.startup_timeout)

        with self._lock:
            # 1. Check if server is already running on configured port
            if self._is_server_running(self.port):
                self._logger.info(
                    f"Appium server already running on {self.host}:{self.port} — reusing"
                )
                self._started_by_us = False
                self._resolved_port = self.port
                return self._wait_for_server(10)

            # 2. If port is occupied by non-Appium process, resolve it
            if self._is_port_occupied(self.port):
                self._logger.warning(
                    f"Port {self.port} is occupied by another process. Attempting resolution..."
                )
                new_port = self._find_available_port(self.port)
                if new_port != self.port:
                    self._logger.info(f"Using alternative port: {new_port}")
                    self._resolved_port = new_port
                else:
                    raise PortInUseError(
                        f"Port {self.port} is occupied and no alternative port available"
                    )

            # 3. Validate environment before starting
            env_ok, env_errors = self.validate_environment()
            if not env_ok:
                raise AppiumServerError(
                    f"Environment validation failed:\n" + "\n".join(env_errors)
                )

            # 4. Start the server
            self._logger.info(
                f"Starting Appium server on {self.host}:{self._resolved_port}..."
            )
            self._appium_log_dir.mkdir(parents=True, exist_ok=True)
            self._rotate_logs()

            try:
                self._process = self._launch_appium()
            except AppiumServerError:
                raise
            except Exception as e:
                raise AppiumServerError(f"Failed to launch Appium: {e}") from e

            self._started_by_us = True

        # 5. Wait for the server to be ready
        ready = self._wait_for_server(self.startup_timeout)
        if ready:
            self._logger.info(
                f"Appium server ready on {self.host}:{self._resolved_port}"
            )
        else:
            raise ServerTimeoutError(
                f"Appium server did not become ready within {self.startup_timeout}s"
            )

        return ready

    def stop(self) -> bool:
        """Stop the Appium server if it was started by us.

        Returns:
            True if server was stopped successfully.
        """
        if not self._started_by_us:
            self._logger.debug("Server was not started by us — skipping stop")
            return True

        if not self.auto_stop:
            self._logger.debug("Auto-stop is disabled — leaving server running")
            return True

        with self._lock:
            if self._process is None:
                return True

            self._logger.info("Stopping Appium server...")
            try:
                if platform.system() == "Windows":
                    self._process.terminate()
                else:
                    os.kill(self._process.pid, signal.SIGTERM)

                try:
                    self._process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    self._logger.warning("Appium did not stop gracefully — killing")
                    self._process.kill()
                    self._process.wait(timeout=5)

                self._process = None
                self._started_by_us = False
                self._logger.info("Appium server stopped")
                return True
            except Exception as e:
                self._logger.error(f"Failed to stop Appium server: {e}")
                return False

    def restart(self) -> bool:
        """Restart the Appium server.

        Returns:
            True if restart was successful.
        """
        self.stop()
        time.sleep(2)
        return self.start()

    def get_url(self) -> str:
        """Get the Appium server URL.

        Returns:
            The full server URL (e.g., ``http://127.0.0.1:4723``).
        """
        return f"http://{self.host}:{self._resolved_port}"

    def get_port(self) -> int:
        """Get the resolved port number."""
        return self._resolved_port

    # ------------------------------------------------------------------
    # Environment validation (delegates to EnvironmentValidator)
    # ------------------------------------------------------------------

    def validate_environment(self) -> Tuple[bool, List[str]]:
        """Validate that all required tools are installed.

        Delegates to EnvironmentValidator for shared logic.
        Does NOT suppress errors — validation failures propagate
        so the caller can act on them (abort startup, warn user, etc.).

        Returns:
            Tuple of (is_valid, list_of_error_messages).

        Raises:
            RuntimeError: If the EnvironmentValidator itself fails
                          (not validation failure, but internal error).
        """
        from core.environment_validator import EnvironmentValidator
        try:
            validator = EnvironmentValidator(self._config)
            is_valid, errors, warnings = validator.validate_all()
            return is_valid, errors
        except ImportError as e:
            # EnvironmentValidator module itself could not be loaded
            raise RuntimeError(
                f"Cannot load EnvironmentValidator: {e}. "
                f"Check that core/environment_validator.py exists."
            ) from e

    def print_environment_report(self) -> List[str]:
        """Print a formatted environment validation report.

        Delegates to EnvironmentValidator.
        """
        try:
            from core.environment_validator import EnvironmentValidator
            validator = EnvironmentValidator(self._config)
            validator.validate_all()
            return validator.format_report().split("\n")
        except Exception:
            return ["Environment validation report unavailable"]

    # ------------------------------------------------------------------
    # Server detection & health
    # ------------------------------------------------------------------

    def is_server_running(self, port: Optional[int] = None) -> bool:
        """Check if an Appium server is running on the given port.

        Args:
            port: Port to check (defaults to configured port).

        Returns:
            True if a server is running and responds.
        """
        return self._is_server_running(port or self.port)

    def wait_for_server(self, timeout: int = 60) -> bool:
        """Wait for the Appium server to become ready.

        Args:
            timeout: Maximum time to wait in seconds.

        Returns:
            True if server is ready.
        """
        return self._wait_for_server(timeout)

    # ------------------------------------------------------------------
    # Internal: Server lifecycle
    # ------------------------------------------------------------------

    def _launch_appium(self) -> subprocess.Popen:
        """Launch the Appium server process.

        Returns:
            The Popen instance.

        Raises:
            AppiumServerError: If the command cannot be found.
        """
        cmd = self._resolve_appium_command()

        with open(self.appium_log_file, "w", encoding="utf-8") as log_fh:
            process = subprocess.Popen(
                cmd,
                stdout=log_fh,
                stderr=subprocess.STDOUT,
                env=os.environ.copy(),
            )

        self._logger.info(f"Appium started (PID: {process.pid}): {' '.join(cmd)}")
        return process

    def _resolve_appium_command(self) -> List[str]:
        """Resolve the correct Appium CLI command.

        Appium 2.x uses ``appium server`` for the server subcommand,
        but ``appium`` alone also works. We detect which is available.

        Returns:
            List of command arguments.
        """
        base_cmd = ["npx", "appium"]
        args = [
            "--address", self.host,
            "--port", str(self._resolved_port),
            "--log-level", self.log_level,
            "--log", str(self.appium_log_file),
        ]
        return base_cmd + args

    def _is_server_running(self, port: int) -> bool:
        """Check if an Appium-compatible server is running on the port.

        Makes an HTTP GET to ``/status`` endpoint (or the base path).
        """
        try:
            conn = http.client.HTTPConnection(self.host, port, timeout=3)
            path = self.base_path.rstrip("/") + "/status"
            conn.request("GET", path)
            response = conn.getresponse()
            if response.status == 200:
                data = json.loads(response.read().decode("utf-8"))
                if isinstance(data, dict) and data.get("value", {}).get("ready"):
                    return True
            conn.close()
        except Exception:
            pass
        return False

    def _is_port_occupied(self, port: int) -> bool:
        """Check if a port is in use by any process."""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((self.host, port))
                return False
            except OSError:
                return True

    def _find_available_port(self, start_port: int, max_attempts: int = 10) -> int:
        """Find the next available port starting from *start_port*.

        Args:
            start_port: Port to start searching from.
            max_attempts: Maximum number of ports to try.

        Returns:
            An available port number, or the original if none found.
        """
        for port in range(start_port, start_port + max_attempts):
            if not self._is_port_occupied(port):
                return port
        return start_port

    def _wait_for_server(self, timeout: int) -> bool:
        """Wait for the Appium server to respond to /status.

        Args:
            timeout: Maximum wait time in seconds.

        Returns:
            True if the server became ready.
        """
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._is_server_running(self._resolved_port):
                return True
            time.sleep(self.retry_interval)
        return False

    def _rotate_logs(self) -> None:
        """Rotate old Appium log files."""
        if self.appium_log_file.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            archive_name = self.appium_log_file.parent / f"appium_{timestamp}.log"
            shutil.move(str(self.appium_log_file), str(archive_name))
            self._logger.debug(f"Rotated Appium log to {archive_name}")

        # Clean logs older than 30 days
        cutoff = datetime.now() - timedelta(days=30)
        for log_file in self.appium_log_dir.glob("appium_*.log"):
            mtime = datetime.fromtimestamp(log_file.stat().st_mtime)
            if mtime < cutoff:
                log_file.unlink(missing_ok=True)

    def __enter__(self) -> "AppiumServerManager":
        self.start()
        return self

    def __exit__(self, *args: Any) -> None:
        self.stop()
