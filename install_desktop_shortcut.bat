@   echo off
cd /d "%~dp0"
echo Installing GateFlow ERP Desktop Shortcut (Offline Mode)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\GateFlow ERP.lnk'); $s.TargetPath = '%~dp0start_erp.bat'; $s.WorkingDirectory = '%~dp0'; $s.Description = 'IMET GateFlow RGP/NRGP ERP (Offline)'; $s.Save()"
echo.
echo Done! "GateFlow ERP" shortcut Desktop par ban gaya hai.
echo Bina internet ke chalane ke liye Desktop se "GateFlow ERP" double-click karein.
pause
