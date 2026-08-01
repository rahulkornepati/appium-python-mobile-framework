# =============================================================================
# Dockerfile - Mobile Automation Framework
# =============================================================================
# Multi-stage build: Base image with Python + Appium + Android SDK

# ---- Stage 1: Base Image ----
FROM python:3.11-slim as base

LABEL maintainer="QA Automation Team"
LABEL description="Mobile Automation Framework with Appium and Android SDK"

# Prevent interactive prompts
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    curl \
    unzip \
    git \
    openjdk-17-jdk-headless \
    libgtk-3-0 \
    libdbus-glib-1-2 \
    libxtst6 \
    libnss3 \
    libxss1 \
    libasound2 \
    xvfb \
    && rm -rf /var/lib/apt/lists/*

# Set Java home
ENV JAVA_HOME=/usr/lib/jvm/java-17-openjdk-amd64
ENV PATH=$JAVA_HOME/bin:$PATH

# ---- Stage 2: Android SDK ----
FROM base as android-sdk

# Android SDK
ENV ANDROID_SDK_ROOT=/opt/android-sdk
ENV ANDROID_HOME=/opt/android-sdk
ENV PATH=$ANDROID_SDK_ROOT/cmdline-tools/latest/bin:$ANDROID_SDK_ROOT/platform-tools:$PATH

# Install Android command line tools
RUN wget -q https://dl.google.com/android/repository/commandlinetools-linux-9477386_latest.zip \
    -O /tmp/cmdline-tools.zip \
    && unzip -q /tmp/cmdline-tools.zip -d /tmp/ \
    && mkdir -p $ANDROID_SDK_ROOT/cmdline-tools \
    && mv /tmp/cmdline-tools $ANDROID_SDK_ROOT/cmdline-tools/latest \
    && rm /tmp/cmdline-tools.zip

# Accept licenses and install required SDK components
RUN yes | sdkmanager --licenses > /dev/null 2>&1 || true
RUN sdkmanager \
    "platform-tools" \
    "platforms;android-33" \
    "build-tools;33.0.0" \
    --sdk_root=$ANDROID_SDK_ROOT

# ---- Stage 3: Appium ----
FROM android-sdk as appium

# Install Node.js for Appium
ENV NODE_VERSION=18.x
RUN curl -fsSL https://deb.nodesource.com/setup_$NODE_VERSION | bash - \
    && apt-get install -y nodejs \
    && rm -rf /var/lib/apt/lists/*

# Install Appium and drivers
RUN npm install -g appium@2.0.0 \
    && appium driver install uiautomator2 \
    && appium plugin install images

# ---- Stage 4: Test Framework ----
FROM appium as test-framework

WORKDIR /app

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the entire project
COPY . .

# Create necessary directories
RUN mkdir -p reports/html reports/allure/results reports/screenshots logs

# Default command
CMD ["python", "-m", "pytest", "tests/", "-v", "--html=reports/html/report.html", "--self-contained-html"]

# =============================================================================
# Build Instructions:
# =============================================================================
# Build: docker build -t mobile-automation-framework .
# 
# Run with emulator:
#   docker run -d --name emulator -p 5554:5554 -p 5555:5555 budtmo/docker-android-x86-12.0
#   docker run --rm --network container:emulator -v $(pwd)/apps:/app/apps mobile-automation-framework
#
# Run standalone (connect to external device/Appium):
#   docker run --rm -e APPIUM_URL=http://host.docker.internal:4723 \
#     -e DEVICE_UDID=emulator-5554 \
#     -v $(pwd)/apps:/app/apps \
#     mobile-automation-framework
