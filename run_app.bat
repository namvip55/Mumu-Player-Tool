@echo off
title MUMU-TOOL Control Center
cd /d "%~dp0"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
start "" pythonw -m src.ui.control_app
if errorlevel 1 (
    python -m src.ui.control_app
)
