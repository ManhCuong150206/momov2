param([ValidateRange(0,10000)][int]$Daily = 0, [ValidateRange(0,100000)][int]$Monthly = 0)
$ErrorActionPreference = 'Stop'
if (($Daily -eq 0) -ne ($Monthly -eq 0)) { throw 'Set both limits or leave both at zero.' }
$root = Split-Path $PSScriptRoot -Parent
$python = (Resolve-Path (Join-Path $root '.venv/Scripts/pythonw.exe')).Path
$action = New-ScheduledTaskAction -Execute $python -WorkingDirectory $root -Argument "-m ml.knowledge.watch --daily $Daily --monthly $Monthly"
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Hours 1)
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 15) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'ScamShield-Research' -Action $action -Trigger $trigger -Settings $settings -Force
