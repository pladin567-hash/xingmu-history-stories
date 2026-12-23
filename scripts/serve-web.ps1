param(
    [int]$Port = 8080
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $PSScriptRoot
$WebDir = Join-Path $Root "web"

Write-Host "=============================================="
Write-Host "  醒木书场 · 本地网页预览已启动"
Write-Host "  请在浏览器打开：http://127.0.0.1:$Port"
Write-Host "  按 Ctrl+C 停止服务"
Write-Host "=============================================="

python -m http.server $Port --bind 127.0.0.1 --directory $WebDir
