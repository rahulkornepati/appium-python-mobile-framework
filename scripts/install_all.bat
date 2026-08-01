@echo off
REM ============================================================================
REM  install_all.bat — One-Click Environment Installer
REM ============================================================================
REM  Automatically installs ALL missing dependencies for the Mobile Automation
REM  Framework on Windows:
REM    • Java JDK 17 (LTS)           — from Adoptium API
REM    • Android SDK (cmdline-tools) — from Google
REM    • Appium Server 2.x           — via npm
REM    • uiautomator2 driver         — via appium CLI
REM    • Python virtual environment  — via python -m venv
REM    • pip packages                — from requirements.txt
REM ============================================================================
TITLE Mobile Automation Framework — One-Click Installer

COLOR 0B
ECHO.
ECHO ============================================================
ECHO   Mobile Automation Framework
ECHO   One-Click Environment Installer
ECHO ============================================================
ECHO.
ECHO  This will automatically install:
ECHO.
ECHO    [1] Java JDK 17 (LTS) from Adoptium
ECHO    [2] Android SDK (cmdline-tools + platform-tools)
ECHO    [3] Appium Server + UiAutomator2 Driver
ECHO    [4] Python Virtual Environment + Dependencies
ECHO.
ECHO  Requirements:
ECHO    - Administrator privileges (for Java installer)
ECHO    - Internet connection (~200 MB download)
ECHO    - Python 3.11+ (already installed on this system)
ECHO    - Node.js 18+ (already installed on this system)
ECHO.
ECHO  Estimated time: 5-15 minutes depending on internet speed.
ECHO.

SET /P CONFIRM="Proceed with installation? (Y/N): "
IF /I "%CONFIRM%" NEQ "Y" (
    ECHO.
    ECHO  Installation cancelled.
    PAUSE
    EXIT /B 0
)

ECHO.
ECHO ============================================================
ECHO  Step 1/4: Checking prerequisites
ECHO ============================================================

REM Check Python
WHERE python >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    ECHO  ERROR: Python not found. Install from https://python.org
    PAUSE
    EXIT /B 1
)
FOR /f "tokens=*" %%i IN ('python --version') DO ECHO  [OK] %%i

REM Check Node.js
WHERE node >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    ECHO  ERROR: Node.js not found. Install from https://nodejs.org
    PAUSE
    EXIT /B 1
)
FOR /f "tokens=*" %%i IN ('node -v') DO ECHO  [OK] Node.js %%i

REM Check Git
WHERE git >nul 2>&1
IF %ERRORLEVEL% EQU 0 (
    FOR /f "tokens=*" %%i IN ('git --version') DO ECHO  [OK] %%i
)

ECHO.
ECHO  Prerequisites met. Starting installation...
ECHO.

REM ── Step 2: Auto-install via Python script ─────────────────────────────────
ECHO ============================================================
ECHO  Step 2/4: Running Python auto-installer
ECHO ============================================================
ECHO.

python scripts\setup_env.py --install

IF %ERRORLEVEL% NEQ 0 (
    ECHO  WARNING: Python auto-installer exited with code %ERRORLEVEL%
    ECHO  Some components may not have installed correctly.
)

ECHO.
REM ── Step 3: Additional Windows-specific setup ─────────────────────────────
ECHO ============================================================
ECHO  Step 3/4: Additional configuration
ECHO ============================================================
ECHO.

REM Add Java to PATH if JAVA_HOME is set
IF DEFINED JAVA_HOME (
    ECHO  [i] JAVA_HOME is set to: %JAVA_HOME%
    ECHO  [i] Make sure %%JAVA_HOME%%\bin is in your PATH.
) ELSE (
    ECHO  [!!] JAVA_HOME not set.
    ECHO  Please set it manually:
    ECHO    setx JAVA_HOME "C:\Program Files\Eclipse Adoptium\jdk-17.0.14.7-hotspot"
)

REM Add Android SDK to PATH
IF DEFINED ANDROID_HOME (
    ECHO  [i] ANDROID_HOME is set to: %ANDROID_HOME%
) ELSE (
    ECHO  [!!] ANDROID_HOME not set.
    ECHO  The Android SDK installer may have set it already.
    ECHO  Check with: echo %%ANDROID_HOME%%
)

ECHO.
REM ── Step 4: Verification ───────────────────────────────────────────────────
ECHO ============================================================
ECHO  Step 4/4: Verification
ECHO ============================================================
ECHO.

python scripts\verify_env.py

ECHO.
ECHO ============================================================
ECHO  Installation Complete!
ECHO ============================================================
ECHO.
ECHO  Next steps:
ECHO    1. Close and re-open your terminal
ECHO    2. Place the Sauce Labs Demo APK in: apps\
ECHO    3. Create an Android emulator:
ECHO       - Open Android Studio > AVD Manager
ECHO       - Or run: python scripts\setup_env.py --emulator
ECHO    4. Start Appium: appium &
ECHO    5. Run tests: python -m pytest tests/ -m smoke -v
ECHO.
ECHO  For detailed setup instructions, see README.md
ECHO.

PAUSE
