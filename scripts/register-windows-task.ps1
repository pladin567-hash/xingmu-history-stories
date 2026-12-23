param(
    [string]$Time = "07:30",
    [int]$Count = 3,
    [switch]$Unregister
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$TaskName = "XingmuDailyHistoryStories"

if ($Unregister) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "已移除 Windows 定时任务：$TaskName"
    exit 0
}

$ScriptPath = Join-Path $PSScriptRoot "run-daily.ps1"
$ActionArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$ScriptPath`" -Count $Count"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $ActionArgs
$Trigger = New-ScheduledTaskTrigger -Daily -At $Time
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName $TaskName -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Host "已注册 Windows 每日定时任务：$TaskName（每天 $Time 自动生成 $Count 篇历史故事）"
