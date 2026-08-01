@echo off
REM ============================================================================
REM  Appium Driver Installer for Windows
REM  Installs Appium Server 2.x and the UiAutomator2 driver.
REM ============================================================================
TITLE Mobile Automation Framework - Appium Setup

ECHO.
ECHO ============================================================
ECHO  Mobile Automation Framework - Appium Setup
ECHO ============================================================
ECHO.

REM ── Check Node.js ──────────────────────────────────────────────────────────
ECHO [1/5] Checking Node.js...
WHERE node >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    ECHO   ERROR: Node.js not found. Install from https://nodejs.org/
    ECHO   Then re-run this script.
    PAUSE
    EXIT /B 1
)
FOR /f "tokens=*" %%i IN ('node -v') DO ECHO   Node.js %%i

REM ── Install Appium globally ────────────────────────────────────────────────
ECHO.
ECHO [2/5] Installing Appium Server 2.x globally...
CALL npm install -g appium
IF %ERRORLEVEL% NEQ 0 (
    ECHO   ERROR: Appium installation failed.
    PAUSE
    EXIT /B 1
)
FOR /f "tokens=*" %%i IN ('appium -v') DO ECHO   Appium %%i installed

REM ── Install UiAutomator2 Driver ────────────────────────────────────────────
ECHO.
ECHO [3/5] Installing UiAutomator2 driver...
CALL appium driver install uiautomator2
IF %ERRORLEVEL% NEQ 0 (
    ECHO   WARNING: UiAutomator2 driver installation had issues.
    ECHO   Try: appium driver install uiautomator2 --source=npm
) ELSE (
    ECHO   UiAutomator2 driver installed successfully.
)

REM ── Verify installed drivers ───────────────────────────────────────────────
ECHO.
ECHO [4/5] Installed Appium drivers:
CALL appium driver list --installed

REM ── (Optional) Install Appium Inspector ────────────────────────────────────
ECHO.
ECHO [5/5] Appium Inspector
ECHO   Download from: https://github.com/AppiumTestDistribution/Appium-Inspector/releases
ECHO   Install the .exe manually.

ECHO.
ECHO ============================================================
ECHO  Appium Setup Complete!
ECHO ============================================================
ECHO.
ECHO Quick start:
ECHO   appium                          # Start Appium server
ECHO   appium --relaxed-security       # Start with relaxed security
ECHO.
ECHO Verify everything by running:
ECHO   python scripts\verify_env.py
ECHO.

PAUSE
