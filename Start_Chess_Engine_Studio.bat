@echo off
cd /d "%~dp0"
if exist "local_engine_server\server.py" cd /d "local_engine_server"
python -c "import websockets" 2>nul || pip install websockets
start "" pythonw server.py
exit
