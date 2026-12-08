@echo off
setlocal
title Phishing Website Detector
pushd "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    echo Project Python environment missing. See "Setup on a new machine" in README.md.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" "scripts\launch_demo.py"
set "detector_exit=%errorlevel%"
popd
if not "%detector_exit%"=="0" pause
exit /b %detector_exit%
