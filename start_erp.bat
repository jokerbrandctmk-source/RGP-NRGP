@echo off
cd /d "%~dp0"
echo Starting GateFlow RGP/NRGP Gate Pass ERP...
start "" http://127.0.0.1:8080
python server.py
pause
