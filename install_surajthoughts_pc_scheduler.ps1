# Registers reliable PC backup tasks for @surajthoughts 4x daily Drive Shorts + 2h Drive cleanup
$RepoDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Wrapper = Join-Path $RepoDir "run_surajthoughts_pc.ps1"

$Settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew

$ActionShorts = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Wrapper`"" -WorkingDirectory $RepoDir
$TriggersShorts = @(
    (New-ScheduledTaskTrigger -Daily -At "08:28AM"),
    (New-ScheduledTaskTrigger -Daily -At "12:28PM"),
    (New-ScheduledTaskTrigger -Daily -At "04:28PM"),
    (New-ScheduledTaskTrigger -Daily -At "08:28PM"),
    (New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME")
)
Register-ScheduledTask -TaskName "SurajYT_Surajthoughts_Shorts" -Action $ActionShorts -Trigger $TriggersShorts -Settings $Settings -Force | Out-Null

$ActionCleanup = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Wrapper`" -CleanupOnly" -WorkingDirectory $RepoDir
$TriggerCleanup = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(10) -RepetitionInterval (New-TimeSpan -Hours 2) -RepetitionDuration (New-TimeSpan -Days 3650)
Register-ScheduledTask -TaskName "SurajYT_Surajthoughts_Cleanup" -Action $ActionCleanup -Trigger $TriggerCleanup -Settings $Settings -Force | Out-Null

Get-ScheduledTask -TaskName "SurajYT_Surajthoughts_Shorts","SurajYT_Surajthoughts_Cleanup" | Select-Object TaskName, State | Format-Table -AutoSize
