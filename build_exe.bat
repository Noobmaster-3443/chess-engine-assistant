@echo off
cd /d "%~dp0"
python -c "import PyInstaller" 2>nul || pip install pyinstaller
python local_engine_server\build_exe.py
pause
