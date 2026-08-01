@echo off
echo ========================================
echo Setting Android Emulator Environment
echo ========================================
echo.

echo [1/3] Setting JAVA_HOME...
setx JAVA_HOME "D:\Rahul's\Projects\Appium_Framework\tools\java\jdk-17.0.19+10"
echo.

echo [2/3] Setting ANDROID_HOME...
setx ANDROID_HOME "%LOCALAPPDATA%\Android\Sdk"
echo.

echo [3/3] Setting ANDROID_SDK_ROOT...
setx ANDROID_SDK_ROOT "%LOCALAPPDATA%\Android\Sdk"
echo.

echo All environment variables configured successfully!
echo.
echo JAVA_HOME: D:\Rahul's\Projects\Appium_Framework\tools\java\jdk-17.0.19+10
echo ANDROID_HOME: %LOCALAPPDATA%\Android\Sdk
echo ANDROID_SDK_ROOT: %LOCALAPPDATA%\Android\Sdk
echo.
echo NOTE: Restart your terminal for changes to take effect.
echo For this session, the variables are set manually below.

set JAVA_HOME=D:\Rahul's\Projects\Appium_Framework\tools\java\jdk-17.0.19+10
set ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk
set ANDROID_SDK_ROOT=%LOCALAPPDATA%\Android\Sdk
set PATH=%JAVA_HOME%\bin;%ANDROID_HOME%\platform-tools;%ANDROID_HOME%\emulator;%ANDROID_HOME%\cmdline-tools\latest\bin;%PATH%

echo.
echo Environment ready for this session.
echo.
