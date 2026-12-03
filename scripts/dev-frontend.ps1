# 启动前端（Windows PowerShell）
# 用法：.\scripts\dev-frontend.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$frontend = Join-Path $root "frontend"

Set-Location $frontend
if (-not (Test-Path "node_modules")) {
    Write-Host "首次运行，安装依赖…" -ForegroundColor Yellow
    npm install --no-audit --no-fund
}

Write-Host "前端启动中： http://127.0.0.1:5173" -ForegroundColor Green
npm run dev
