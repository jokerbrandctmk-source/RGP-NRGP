$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\GateFlow ERP"
$DesktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "GateFlow ERP.lnk"
$StartMenuDir = Join-Path ([Environment]::GetFolderPath("Programs")) "GateFlow ERP"
$RegKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\GateFlowERP"

if (Test-Path $DesktopShortcut) { Remove-Item $DesktopShortcut -Force }
if (Test-Path $StartMenuDir) { Remove-Item $StartMenuDir -Recurse -Force }
if (Test-Path $RegKey) { Remove-Item $RegKey -Force }
if (Test-Path $InstallDir) { Remove-Item $InstallDir -Recurse -Force }
Write-Host "GateFlow ERP uninstalled successfully."
