@echo off
pip install pyinstaller
pyinstaller --onefile --noconsole --add-data "stability.py;." gui.py
pause
