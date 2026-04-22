```bat id="build_bat_full"
@echo off
echo Building Smart Cleaner Pro...

pip install pyinstaller

pyinstaller --onefile --noconsole gui.py

echo.
echo Build complete!
echo EXE location: dist\gui.exe
pause