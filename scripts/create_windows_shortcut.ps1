$ErrorActionPreference = "Stop"

$desktop = [Environment]::GetFolderPath("Desktop")
$terminal = (Get-Command "wt.exe" -ErrorAction Stop).Source
$ubuntu = (Get-Command "ubuntu.exe" -ErrorAction Stop).Source
$shortcutPath = Join-Path $desktop "42 Exam Simulator.lnk"

$arguments = @(
    "-w new"
    "new-tab"
    '--title "42 Exam Simulator"'
    "wsl.exe -d Ubuntu"
    "--cd /root/42-exam-session"
    "-- bash -lic"
    '"/root/.local/bin/examshell --workspace /root/42-exam-session/exam; exec bash -l"'
) -join " "

$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $terminal
$shortcut.Arguments = $arguments
$shortcut.WorkingDirectory = "C:\Windows\System32"
$shortcut.IconLocation = "$ubuntu,0"
$shortcut.Description = "Start the 42 Exam Simulator in Ubuntu"
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Output $shortcutPath
