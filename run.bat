@echo off
title Smart Cleaner Pro

net session >nul 2>&1
if %errorLevel% neq 0 (
    powershell -Command "Start-Process cmd -ArgumentList '/c cd /d %~dp0 && run.bat' -Verb RunAs"
    exit
)

cd /d %~dp0
python gui.py
pause