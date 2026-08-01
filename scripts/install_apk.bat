@echo off
echo ========================================
echo Installing SwagLabs APK on Device
echo ========================================
echo.

set DEVICE_UDID=9TUK5TYL7HDI8DRG
set APK_PATH=%~dp0..\apps\sauce-labs-demo.apk

echo Device: %DEVICE_UDID%
echo APK: %APK_PATH%
echo.

adb -s %DEVICE_UDID% install -r -t -d "%APK_PATH%"
if %ERRORLEVEL% EQU 0 (
    echo.
    echo [SUCCESS] APK installed successfully!
) else (
    echo.
    echo [WARNING] Install completed with warnings (exit code: %ERRORLEVEL%)
)

echo.
echo Listing installed packages matching "swag":
adb -s %DEVICE_UDID% shell pm list packages | findstr /I "swag" 2>&1
echo.
pause
