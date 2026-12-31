Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$SourceDir = Split-Path -Parent $PSScriptRoot
$InstallDir = Join-Path $env:LOCALAPPDATA "Programs\GateFlow ERP"
$IconPath = Join-Path $InstallDir "static\gateflow-icon-v2.ico"
$DesktopPath = [Environment]::GetFolderPath("Desktop")
$StartMenuDir = Join-Path ([Environment]::GetFolderPath("Programs")) "GateFlow ERP"

$form = New-Object System.Windows.Forms.Form
$form.Text = "GateFlow ERP — Software Setup"
$form.Size = New-Object System.Drawing.Size(500, 320)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.BackColor = [System.Drawing.Color]::White

$sourceIcon = Join-Path $SourceDir "static\gateflow-icon-v2.ico"
if (Test-Path $sourceIcon) {
    $form.Icon = New-Object System.Drawing.Icon($sourceIcon)
}

$title = New-Object System.Windows.Forms.Label
$title.Text = "IMET GateFlow ERP Setup"
$title.Font = New-Object System.Drawing.Font("Segoe UI", 16, [System.Drawing.FontStyle]::Bold)
$title.ForeColor = [System.Drawing.Color]::FromArgb(15, 23, 42)
$title.Location = New-Object System.Drawing.Point(24, 20)
$title.Size = New-Object System.Drawing.Size(440, 34)
$form.Controls.Add($title)

$desc = New-Object System.Windows.Forms.Label
$desc.Text = "Install RGP / NRGP Gate Pass Management Software on this PC.`r`nWorks completely offline after installation with local SQLite database."
$desc.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$desc.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$desc.Location = New-Object System.Drawing.Point(24, 58)
$desc.Size = New-Object System.Drawing.Size(440, 40)
$form.Controls.Add($desc)

$locLabel = New-Object System.Windows.Forms.Label
$locLabel.Text = "Install Folder: $InstallDir"
$locLabel.Font = New-Object System.Drawing.Font("Segoe UI", 8.5)
$locLabel.ForeColor = [System.Drawing.Color]::FromArgb(51, 65, 85)
$locLabel.Location = New-Object System.Drawing.Point(24, 108)
$locLabel.Size = New-Object System.Drawing.Size(440, 22)
$form.Controls.Add($locLabel)

$chkDesktop = New-Object System.Windows.Forms.CheckBox
$chkDesktop.Text = "Create Desktop Shortcut (IMET GateFlow ERP)"
$chkDesktop.Checked = $true
$chkDesktop.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$chkDesktop.Location = New-Object System.Drawing.Point(24, 136)
$chkDesktop.Size = New-Object System.Drawing.Size(360, 24)
$form.Controls.Add($chkDesktop)

$chkStart = New-Object System.Windows.Forms.CheckBox
$chkStart.Text = "Add to Windows Start Menu"
$chkStart.Checked = $true
$chkStart.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$chkStart.Location = New-Object System.Drawing.Point(24, 162)
$chkStart.Size = New-Object System.Drawing.Size(360, 24)
$form.Controls.Add($chkStart)

$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Location = New-Object System.Drawing.Point(24, 198)
$progress.Size = New-Object System.Drawing.Size(436, 18)
$progress.Visible = $false
$form.Controls.Add($progress)

$status = New-Object System.Windows.Forms.Label
$status.Text = "Ready to install."
$status.Font = New-Object System.Drawing.Font("Segoe UI", 9)
$status.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$status.Location = New-Object System.Drawing.Point(24, 220)
$status.Size = New-Object System.Drawing.Size(436, 20)
$form.Controls.Add($status)

$btnInstall = New-Object System.Windows.Forms.Button
$btnInstall.Text = "Install Software"
$btnInstall.Font = New-Object System.Drawing.Font("Segoe UI", 9.5, [System.Drawing.FontStyle]::Bold)
$btnInstall.BackColor = [System.Drawing.Color]::FromArgb(220, 38, 38)
$btnInstall.ForeColor = [System.Drawing.Color]::White
$btnInstall.FlatStyle = "Flat"
$btnInstall.Location = New-Object System.Drawing.Point(240, 244)
$btnInstall.Size = New-Object System.Drawing.Size(130, 32)
$form.Controls.Add($btnInstall)

$btnCancel = New-Object System.Windows.Forms.Button
$btnCancel.Text = "Cancel"
$btnCancel.Font = New-Object System.Drawing.Font("Segoe UI", 9.5)
$btnCancel.Location = New-Object System.Drawing.Point(378, 244)
$btnCancel.Size = New-Object System.Drawing.Size(82, 32)
$btnCancel.Add_Click({ $form.Close() })
$form.Controls.Add($btnCancel)

$btnInstall.Add_Click({
    $btnInstall.Enabled = $false
    $btnCancel.Enabled = $false
    $progress.Visible = $true
    $progress.Value = 15
    $status.Text = "Creating installation folder..."
    [System.Windows.Forms.Application]::DoEvents()

    try {
        New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null

        $filesToCopy = @("server.py", "db.py", "pdf_export.py", "xlsx_export.py", "launcher.pyw", "start_erp.bat", "requirements.txt")
        foreach ($f in $filesToCopy) {
            $src = Join-Path $SourceDir $f
            if (Test-Path $src) {
                Copy-Item -Path $src -Destination (Join-Path $InstallDir $f) -Force
            }
        }
        $progress.Value = 45
        $status.Text = "Copying software files & icons..."
        [System.Windows.Forms.Application]::DoEvents()

        Copy-Item -Path (Join-Path $SourceDir "static") -Destination $InstallDir -Recurse -Force
        Copy-Item -Path (Join-Path $SourceDir "installer\Uninstall_GateFlow_ERP.ps1") -Destination (Join-Path $InstallDir "Uninstall_GateFlow_ERP.ps1") -Force

        # Preserve existing database if user reinstalls; copy initial DB only if absent
        $dataSrc = Join-Path $SourceDir "data"
        $dataDst = Join-Path $InstallDir "data"
        if ((Test-Path $dataSrc) -and -not (Test-Path (Join-Path $dataDst "gatepass_erp.db"))) {
            Copy-Item -Path $dataSrc -Destination $InstallDir -Recurse -Force
        }

        $progress.Value = 70
        $status.Text = "Creating shortcuts..."
        [System.Windows.Forms.Application]::DoEvents()

        $pythonw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
        if (-not $pythonw) { $pythonw = (Get-Command python.exe -ErrorAction SilentlyContinue).Source }
        $launcherFile = Join-Path $InstallDir "launcher.pyw"
        $ws = New-Object -ComObject WScript.Shell

        if ($chkDesktop.Checked) {
            $deskLink = $ws.CreateShortcut((Join-Path $DesktopPath "GateFlow ERP.lnk"))
            $deskLink.TargetPath = $pythonw
            $deskLink.Arguments = "`"$launcherFile`""
            $deskLink.WorkingDirectory = $InstallDir
            if (Test-Path $IconPath) { $deskLink.IconLocation = $IconPath }
            $deskLink.Description = "IMET GateFlow RGP/NRGP Gate Pass ERP"
            $deskLink.Save()
        }

        if ($chkStart.Checked) {
            New-Item -ItemType Directory -Force -Path $StartMenuDir | Out-Null
            $startLink = $ws.CreateShortcut((Join-Path $StartMenuDir "GateFlow ERP.lnk"))
            $startLink.TargetPath = $pythonw
            $startLink.Arguments = "`"$launcherFile`""
            $startLink.WorkingDirectory = $InstallDir
            if (Test-Path $IconPath) { $startLink.IconLocation = $IconPath }
            $startLink.Description = "IMET GateFlow RGP/NRGP Gate Pass ERP"
            $startLink.Save()
        }

        $progress.Value = 88
        $status.Text = "Registering software in Windows..."
        [System.Windows.Forms.Application]::DoEvents()

        $regKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\GateFlowERP"
        New-Item -Path $regKey -Force | Out-Null
        Set-ItemProperty -Path $regKey -Name "DisplayName" -Value "GateFlow ERP (IMET RGP/NRGP)"
        Set-ItemProperty -Path $regKey -Name "DisplayVersion" -Value "1.0.0"
        Set-ItemProperty -Path $regKey -Name "Publisher" -Value "International Mechatronics Engineering & Technologies"
        Set-ItemProperty -Path $regKey -Name "InstallLocation" -Value $InstallDir
        Set-ItemProperty -Path $regKey -Name "DisplayIcon" -Value $IconPath
        Set-ItemProperty -Path $regKey -Name "UninstallString" -Value "powershell.exe -ExecutionPolicy Bypass -File `"$InstallDir\Uninstall_GateFlow_ERP.ps1`""

        $progress.Value = 100
        $status.Text = "Installation complete!"
        [System.Windows.Forms.Application]::DoEvents()
        # Refresh Windows icon cache so new 3D icon shows immediately
        Start-Process -FilePath "ie4uinit.exe" -ArgumentList "-show" -NoNewWindow -ErrorAction SilentlyContinue

        $res = [System.Windows.Forms.MessageBox]::Show(
            "GateFlow ERP successfully installed!`r`n`r`nInstalled at:`r`n$InstallDir`r`n`r`nLaunch GateFlow ERP now?",
            "Setup Complete",
            [System.Windows.Forms.MessageBoxButtons]::YesNo,
            [System.Windows.Forms.MessageBoxIcon]::Information
        )
        if ($res -eq [System.Windows.Forms.DialogResult]::Yes) {
            Start-Process -FilePath $pythonw -ArgumentList "`"$launcherFile`"" -WorkingDirectory $InstallDir
        }
        $form.Close()
    }
    catch {
        [System.Windows.Forms.MessageBox]::Show("Installation error:`r`n$($_.Exception.Message)", "Error", [System.Windows.Forms.MessageBoxButtons]::OK, [System.Windows.Forms.MessageBoxIcon]::Error)
        $btnInstall.Enabled = $true
        $btnCancel.Enabled = $true
    }
})

[void]$form.ShowDialog()
