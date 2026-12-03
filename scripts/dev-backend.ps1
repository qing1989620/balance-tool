# 启动后端（Windows PowerShell）
# 用法：.\scripts\dev-backend.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"

if (-not (Test-Path (Join-Path $backend ".env"))) {
    Copy-Item (Join-Path $backend ".env.example") (Join-Path $backend ".env")
    Write-Host "已从 .env.example 创建 .env，请填入模型密钥" -ForegroundColor Yellow
}

Set-Location $backend
Write-Host "后端启动中： http://127.0.0.1:8000  (文档 /docs)" -ForegroundColor Green
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
