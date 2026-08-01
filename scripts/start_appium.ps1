# Start Appium using system-level environment variables (JAVA_HOME, ANDROID_HOME)
# These should already be configured at the SYSTEM level via setx /M
# No hardcoded paths needed.

$javaHome = $env:JAVA_HOME
$androidHome = $env:ANDROID_HOME
$androidSdkRoot = $env:ANDROID_SDK_ROOT

Write-Output "=" * 60
Write-Output "Starting Appium Server with system environment variables"
Write-Output "=" * 60
Write-Output ""
Write-Output "JAVA_HOME: $javaHome"
Write-Output "ANDROID_HOME: $androidHome"
Write-Output "ANDROID_SDK_ROOT: $androidSdkRoot"
Write-Output ""

# Verify Java
if ($javaHome) {
    $javaPath = Join-Path $javaHome "bin\java.exe"
    if (Test-Path $javaPath) {
        Write-Output "Java found at: $javaPath"
        & $javaPath -version
        Write-Output ""
    } else {
        Write-Warning "java.exe not found at $javaPath — JAVA_HOME may be incorrect"
    }
} else {
    Write-Warning "JAVA_HOME is not set — Appium may fail to start"
}

# Verify Android SDK
if ($androidHome) {
    $adbPath = Join-Path $androidHome "platform-tools\adb.exe"
    if (Test-Path $adbPath) {
        Write-Output "ADB found at: $adbPath"
    } else {
        Write-Warning "adb.exe not found at $adbPath — ANDROID_HOME may be incorrect"
    }
} else {
    Write-Warning "ANDROID_HOME is not set — Appium may fail to start"
}

Write-Output ""
Write-Output "Starting Appium server..."
Write-Output ""

# Start Appium — uses system env vars automatically
npx appium server -a 127.0.0.1 -p 4723 --log-level info
