"""Report Manager for generating test execution reports.

Generates the same report artifacts as the reference Selenium framework:
  - summary.json       Structured JSON summary of the entire run
  - .results_*.jsonl   JSON Lines file (one line per test result)
  - environment.properties   Key=value environment metadata
  - failed_tests.txt   List of failed test node IDs (one per line)
  - report.html        pytest-html self-contained report
  - junit.xml          JUnit XML report (via pytest --junitxml)
  - execution.log      Execution log
  - screenshots/       Failure screenshot directory
"""

import json
import logging
import platform
import shutil
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Optional


LOGGER_NAME = "mobile_framework"


@dataclass
class TestResult:
    """Immutable test result record matching the reference format."""

    nodeid: str
    outcome: str  # "passed" | "failed" | "skipped"
    duration_seconds: float
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    screenshot: Optional[str] = None
    error: Optional[str] = None


@dataclass
class ReportManager:
    """Manages all report artifacts for a single test run.

    Mirrors the structure and behaviour of the Selenium framework's
    ReportManager so that consumers see the identical set of files.
    """

    root_dir: Path
    run_id: str
    retention_days: int = 30

    # ── Mutable state ────────────────────────────────────────────────────────
    environment: dict[str, str] = field(default_factory=dict)
    results: list[TestResult] = field(default_factory=list)

    # ── Timing ───────────────────────────────────────────────────────────────
    suite_start_epoch: float = field(default_factory=time.perf_counter)
    suite_start_timestamp: str = field(
        default_factory=lambda: datetime.now().astimezone().isoformat(timespec="seconds")
    )

    def __post_init__(self) -> None:
        self.reports_root = self.root_dir / "reports"
        self.report_dir = self.reports_root / self.run_id
        self.screenshot_dir = self.report_dir / "screenshots"
        self.html_report = self.report_dir / "report.html"
        self.execution_log = self.report_dir / "execution.log"
        self.summary_file = self.report_dir / "summary.json"
        self.environment_file = self.report_dir / "environment.properties"
        self.failed_tests_file = self.report_dir / "failed_tests.txt"
        self.junit_report = self.report_dir / "junit.xml"

        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.screenshot_dir.mkdir(parents=True, exist_ok=True)

        self.environment.update(self._default_environment())

    # ── Factory ──────────────────────────────────────────────────────────────

    @staticmethod
    def timestamped_run_id() -> str:
        """Return a timestamp like ``20260701_203251``."""
        return datetime.now().strftime("%Y%m%d_%H%M%S")

    # ── Housekeeping ─────────────────────────────────────────────────────────

    def cleanup_old_reports(self) -> None:
        """Remove report directories older than *retention_days*."""
        if not self.reports_root.exists():
            return
        cutoff = datetime.now() - timedelta(days=self.retention_days)
        for child in self.reports_root.iterdir():
            if not child.is_dir() or child == self.report_dir:
                continue
            mtime = datetime.fromtimestamp(child.stat().st_mtime)
            if mtime < cutoff:
                shutil.rmtree(child, ignore_errors=True)

    # ── Logging ──────────────────────────────────────────────────────────────

    def configure_logging(self) -> logging.Logger:
        """Set up a file + console logger writing to *execution.log*."""
        logger = logging.getLogger(LOGGER_NAME)
        logger.setLevel(logging.INFO)
        logger.propagate = False

        fmt = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        logger.handlers.clear()

        fh = logging.FileHandler(self.execution_log, encoding="utf-8")
        fh.setLevel(logging.INFO)
        fh.setFormatter(fmt)

        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)

        logger.addHandler(fh)
        logger.addHandler(ch)
        return logger

    # ── Environment metadata ─────────────────────────────────────────────────

    def update_environment(self, **values: Optional[str]) -> None:
        """Merge *values* into the environment dict (skips ``None``)."""
        for key, value in values.items():
            if value is not None:
                self.environment[key] = str(value)

    def write_environment_properties(self) -> None:
        """Write ``environment.properties`` (sorted, key=value)."""
        with self.environment_file.open("w", encoding="utf-8") as fh:
            for key in sorted(self.environment):
                fh.write(f"{key}={self.environment[key]}\n")

    # ── Result recording ─────────────────────────────────────────────────────

    def add_result(self, result: TestResult) -> None:
        """Append *result* to the in-memory list."""
        self.results.append(result)

    def append_result_record(self, result: TestResult, worker_id: str) -> None:
        """Append a JSON line to ``.results_{worker_id}.jsonl``."""
        record_file = self.report_dir / f".results_{worker_id}.jsonl"
        with record_file.open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {
                        "nodeid": result.nodeid,
                        "outcome": result.outcome,
                        "duration_seconds": result.duration_seconds,
                        "start_time": result.start_time,
                        "end_time": result.end_time,
                        "screenshot": result.screenshot,
                        "error": result.error,
                    }
                )
            )
            fh.write("\n")

    def load_result_records(self) -> None:
        """Re-read all ``.results_*.jsonl`` files, restoring *results*."""
        loaded: list[TestResult] = []
        for record_file in sorted(self.report_dir.glob(".results_*.jsonl")):
            with record_file.open(encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        loaded.append(TestResult(**json.loads(line)))
        if loaded:
            self.results = loaded

    # ── Final artifact generation ────────────────────────────────────────────

    def write_summary(self) -> None:
        """Write ``summary.json`` (same structure as the Selenium framework)."""
        total_duration = time.perf_counter() - self.suite_start_epoch
        counts = {
            "passed": sum(1 for r in self.results if r.outcome == "passed"),
            "failed": sum(1 for r in self.results if r.outcome == "failed"),
            "skipped": sum(1 for r in self.results if r.outcome == "skipped"),
        }

        summary: dict[str, Any] = {
            "run_id": self.run_id,
            "started_at": self.suite_start_timestamp,
            "finished_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "total_duration_seconds": round(total_duration, 3),
            "total_tests": len(self.results),
            "counts": counts,
            "environment": self.environment,
            "artifacts": {
                "report_html": str(self.html_report),
                "execution_log": str(self.execution_log),
                "screenshots": str(self.screenshot_dir),
                "environment_properties": str(self.environment_file),
                "failed_tests": str(self.failed_tests_file),
                "junit_xml": str(self.junit_report),
            },
            "tests": [
                {
                    "nodeid": r.nodeid,
                    "outcome": r.outcome,
                    "duration_seconds": round(r.duration_seconds, 3),
                    "start_time": r.start_time,
                    "end_time": r.end_time,
                    "screenshot": r.screenshot,
                    "error": r.error,
                }
                for r in self.results
            ],
        }

        with self.summary_file.open("w", encoding="utf-8") as fh:
            json.dump(summary, fh, indent=2)

    def write_failed_tests(self) -> None:
        """Write ``failed_tests.txt`` (one nodeid per line, empty file if none)."""
        failed = [r.nodeid for r in self.results if r.outcome == "failed"]
        with self.failed_tests_file.open("w", encoding="utf-8") as fh:
            fh.write("\n".join(failed))
            if failed:
                fh.write("\n")

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _default_environment(self) -> dict[str, str]:
        return {
            "execution_timestamp": self.suite_start_timestamp,
            "os": platform.platform(),
            "python_version": sys.version.replace("\n", " "),
            "run_id": self.run_id,
        }
