param(
    [int]$Count = 3,
    [string]$Date = "",
    [switch]$Offline,
    [switch]$Force,
    [switch]$PreferLive
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $PSScriptRoot
Push-Location $Root
try {
    $argsList = @("-m", "pipeline.run", "--count", $Count.ToString())
    if ($Date) { $argsList += @("--date", $Date) }
    if ($Offline) { $argsList += "--offline" }
    if ($Force) { $argsList += "--force" }
    if ($PreferLive) { $argsList += "--prefer-live" }

    & python @argsList
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}
finally {
    Pop-Location
}
