// =============================================================================
// Jenkins Pipeline - Mobile Automation Framework
// =============================================================================
// Declarative pipeline for executing mobile tests in CI/CD.

pipeline {
    agent any

    environment {
        // Project configuration
        PROJECT_DIR = "MobileAutomationFramework"
        PYTHON = "python3"
        PIP = "pip3"

        // Appium configuration
        APPIUM_PORT = "4723"
        APPIUM_HOST = "localhost"

        // Test configuration
        TEST_ENV = "${params.TEST_ENV}"
        DEVICE_UDID = "${params.DEVICE_UDID}"
        APK_PATH = "${params.APK_PATH}"

        // Reporting
        ALLURE_RESULTS = "${WORKSPACE}/${PROJECT_DIR}/reports/allure/results"
        ALLURE_REPORT = "${WORKSPACE}/${PROJECT_DIR}/reports/allure"
        HTML_REPORT = "${WORKSPACE}/${PROJECT_DIR}/reports/html"
    }

    parameters {
        choice(
            name: 'TEST_ENV',
            choices: ['qa', 'dev', 'uat', 'production'],
            description: 'Target environment'
        )
        string(
            name: 'DEVICE_UDID',
            defaultValue: 'emulator-5554',
            description: 'Device UDID to run tests on'
        )
        string(
            name: 'APK_PATH',
            defaultValue: 'apps/sauce-labs-demo.apk',
            description: 'Path to the APK file'
        )
        choice(
            name: 'TEST_SUITE',
            choices: ['smoke', 'regression', 'sanity', 'all'],
            description: 'Test suite to execute'
        )
        string(
            name: 'PARALLEL_WORKERS',
            defaultValue: '2',
            description: 'Number of parallel workers'
        )
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    dir(PROJECT_DIR) {
                        echo "Checked out ${PROJECT_DIR}"
                    }
                }
            }
        }

        stage('Setup Environment') {
            steps {
                script {
                    dir(PROJECT_DIR) {
                        echo "Setting up Python environment..."
                        sh """
                            ${PYTHON} -m venv venv
                            . venv/bin/activate
                            ${PIP} install --upgrade pip
                            ${PIP} install -r requirements.txt
                        """
                    }
                }
            }
        }

        stage('Start Appium Server') {
            steps {
                script {
                    echo "Starting Appium server on port ${APPIUM_PORT}..."
                    sh """
                        appium --address ${APPIUM_HOST} --port ${APPIUM_PORT} \
                               --log appium.log \
                               --relaxed-security &
                        sleep 5
                    """
                }
            }
        }

        stage('Start Emulator (if needed)') {
            when {
                expression {
                    return params.DEVICE_UDID.startsWith('emulator')
                }
            }
            steps {
                script {
                    echo "Starting Android emulator..."
                    sh """
                        echo "no" | avdmanager create avd -n test_device -k "system-images;android-31;google_apis;x86_64" || true
                        emulator -avd test_device -no-window -no-audio -no-boot-anim &
                        adb wait-for-device
                        adb shell settings put global window_animation_scale 0.0
                        adb shell settings put global transition_animation_scale 0.0
                        adb shell settings put global animator_duration_scale 0.0
                        echo "Emulator started"
                    """
                }
            }
        }

        stage('Copy APK') {
            steps {
                script {
                    dir(PROJECT_DIR) {
                        // Install the app if provided
                        if (fileExists(params.APK_PATH)) {
                            sh """
                                adb install -r -d ${APK_PATH} || true
                            """
                        }
                    }
                }
            }
        }

        stage('Execute Tests') {
            steps {
                script {
                    dir(PROJECT_DIR) {
                        echo "Executing ${params.TEST_SUITE} tests..."

                        // Build pytest command based on selected suite
                        def testArgs = ""
                        switch (params.TEST_SUITE) {
                            case "smoke":
                                testArgs = "-m smoke"
                                break
                            case "regression":
                                testArgs = "-m regression"
                                break
                            case "sanity":
                                testArgs = "-m sanity"
                                break
                            default:
                                testArgs = ""
                                break
                        }

                        // Add parallel execution
                        def parallelArg = ""
                        if (params.PARALLEL_WORKERS.toInteger() > 1) {
                            parallelArg = "-n ${params.PARALLEL_WORKERS}"
                        }

                        // Add Allure
                        def allureArg = "--alluredir=${ALLURE_RESULTS}"

                        // Run tests
                        sh """
                            . venv/bin/activate
                            export TEST_ENV=${TEST_ENV}
                            export DEVICE_UDID=${DEVICE_UDID}
                            export APP_PATH=${APK_PATH}

                            ${PYTHON} -m pytest tests/ \
                                ${testArgs} \
                                ${parallelArg} \
                                ${allureArg} \
                                --html=${HTML_REPORT}/report.html \
                                --self-contained-html \
                                --reruns 2 \
                                -v \
                                --tb=long
                        """
                    }
                }
            }
        }

        stage('Generate Reports') {
            steps {
                script {
                    dir(PROJECT_DIR) {
                        echo "Generating reports..."

                        // Generate Allure report
                        sh """
                            allure generate ${ALLURE_RESULTS} -o ${ALLURE_REPORT} --clean || true
                        """
                    }
                }
            }
        }
    }

    post {
        always {
            script {
                echo "Cleaning up..."

                // Stop Appium server
                sh """
                    pkill -f appium || true
                """

                // Archive reports
                archiveArtifacts artifacts: "${PROJECT_DIR}/reports/**/*", fingerprint: true

                // Publish HTML report
                publishHTML(target: [
                    reportName: 'Test Report',
                    reportDir: "${PROJECT_DIR}/reports/html",
                    reportFiles: 'report.html',
                    keepAll: true,
                    allowMissing: true,
                ])

                // Publish allure report
                allure(
                    includeProperties: false,
                    results: [[path: "${PROJECT_DIR}/reports/allure/results"]]
                )

                // Clean up workspace
                cleanWs()
            }
        }

        success {
            echo "Tests executed successfully!"
        }

        failure {
            echo "Tests failed. Check the reports for details."
            currentBuild.result = 'FAILURE'
        }
    }
}
