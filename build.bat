@echo off
pip install pyinstaller
pyinstaller --onefile --noconsole app\gui.py
pause