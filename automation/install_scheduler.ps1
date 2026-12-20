$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"
$script = Join-Path $root "automation\run_weekly.py"

if (!(Test-Path $python)) {
    throw "Run start.bat first."
}

if (!(Test-Path (Join-Path $root ".venv\installed.ok"))) {
    throw "Complete dependency installation first."
}

$action = New-ScheduledTaskAction `
    -Execute $python `
    -Argument ('"' + $script + '"') `
    -WorkingDirectory $root

$trigger = New-ScheduledTaskTrigger `
    -Weekly `
    -DaysOfWeek Monday `
    -At 9am

$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6)

Register-ScheduledTask `
    -TaskName "BerlinRentalWeeklyUpdate" `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Description "Weekly rental collection and model retraining" `
    -Force

Write-Host "Weekly automation installed successfully."
