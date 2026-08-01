@echo off
REM ============================================================================
REM  Configure Environment Variables for Mobile Automation Framework
REM ============================================================================
REM  Run this script as Administrator to set system-wide environment variables.
REM  Run without Admin to set user-level environment variables.
REM ============================================================================
TITLE Mobile Automation Framework - Environment Configuration

ECHO.
ECHO ============================================================
ECHO  Configuring Environment Variables
ECHO ============================================================
ECHO.
ECHO This script will help you set up JAVA_HOME, ANDROID_HOME, and
ECHO ANDROID_SDK_ROOT environment variables.
ECHO.

REM ── Detect Android SDK ─────────────────────────────────────────────────────
ECHO [1/3] Detecting Android SDK location...

SET FOUND_ANDROID_HOME=
SET POSSIBLE_PATHS=^
    "%LOCALAPPDATA%\Android\Sdk" ^
    "%USERPROFILE%\AppData\Local\Android\Sdk" ^
    "C:\Android\Sdk" ^
    "C:\Android"

FOR %%p IN (%POSSIBLE_PATHS%) DO (
    IF EXIST "%%p\platform-tools" (
        SET FOUND_ANDROID_HOME=%%p
        GOTO :ANDROID_FOUND
    )
)

:ANDROID_FOUND
IF DEFINED FOUND_ANDROID_HOME (
    ECHO   Found Android SDK at: %FOUND_ANDROID_HOME%
) ELSE (
    ECHO   Android SDK not found at common locations.
    ECHO.
    SET /P ANDROID_HOME_USER="Enter Android SDK path (or press Enter to skip): "
    IF DEFINED ANDROID_HOME_USER (
        SET "FOUND_ANDROID_HOME=%ANDROID_HOME_USER%"
    )
)

REM ── Detect Java ────────────────────────────────────────────────────────────
ECHO.
ECHO [2/3] Detecting Java installation...

SET FOUND_JAVA_HOME=
WHERE java >nul 2>&1
IF %ERRORLEVEL% EQU 0 (
    FOR /f "tokens=*" %%i IN ('where java') DO (
        SET JAVA_PATH=%%i
    )
    REM Get the JDK root from the java.exe path
    FOR %%i IN ("%JAVA_PATH%") DO SET "FOUND_JAVA_HOME=%%~dpi..\.."
    ECHO   Java detected at: %FOUND_JAVA_HOME%
) ELSE (
    ECHO   Java not found.
    ECHO   Install Java 17 from: https://adoptium.net/temurin/releases/?version=17
    SET /P FOUND_JAVA_HOME="Enter JAVA_HOME path (or press Enter to skip): "
)

REM ── Set Environment Variables ──────────────────────────────────────────────
ECHO.
ECHO [3/3] Setting environment variables...
ECHO.
ECHO   This will set:
ECHO.
IF DEFINED FOUND_ANDROID_HOME (
    ECHO     ANDROID_HOME     = %FOUND_ANDROID_HOME%
    ECHO     ANDROID_SDK_ROOT = %FOUND_ANDROID_HOME%
)
IF DEFINED FOUND_JAVA_HOME (
    ECHO     JAVA_HOME        = %FOUND_JAVA_HOME%
)
ECHO.

SET /P CONFIRM="Apply these settings? (Y/N): "
IF /I "%CONFIRM%" NEQ "Y" (
    ECHO   Skipped.
    GOTO :SHOW_MANUAL
)

REM Set user-level environment variables
IF DEFINED FOUND_ANDROID_HOME (
    SETX ANDROID_HOME "%FOUND_ANDROID_HOME%"
    SETX ANDROID_SDK_ROOT "%FOUND_ANDROID_HOME%"
    ECHO   ANDROID_HOME set.
    ECHO   ANDROID_SDK_ROOT set.
)
IF DEFINED FOUND_JAVA_HOME (
    SETX JAVA_HOME "%FOUND_JAVA_HOME%"
    ECHO   JAVA_HOME set.
)

ECHO.
ECHO   Environment variables applied (user-level).
ECHO   Restart your terminal or log out/in for changes to take effect.

GOTO :EOF

:SHOW_MANUAL
ECHO.
ECHO ============================================================
ECHO  Manual Configuration Instructions
ECHO ============================================================
ECHO.
ECHO Open: System Properties ^> Advanced ^> Environment Variables
ECHO.
IF DEFINED FOUND_ANDROID_HOME (
    ECHO ANDROID_HOME     = %FOUND_ANDROID_HOME%
    ECHO ANDROID_SDK_ROOT = %FOUND_ANDROID_HOME%
)
IF DEFINED FOUND_JAVA_HOME (
    ECHO JAVA_HOME        = %FOUND_JAVA_HOME%
)
ECHO.
ECHO Add to PATH:
ECHO   %%ANDROID_HOME%%\platform-tools
ECHO   %%ANDROID_HOME%%\emulator
ECHO   %%ANDROID_HOME%%\tools
ECHO   %%ANDROID_HOME%%\tools\bin
ECHO   %%JAVA_HOME%%\bin
ECHO.
ECHO Then restart your terminal and run:
ECHO   python scripts\verify_env.py

PAUSE
