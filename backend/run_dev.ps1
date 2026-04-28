# 在「本仓库 backend 目录」启动 API，避免在其它路径执行 uvicorn 导致跑的是旧代码（无工衣路由）。
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

Write-Host "=== Backend dev ===" 
Write-Host "Working directory: $(Get-Location)"
if (Test-Path ".\.venv\Scripts\Activate.ps1") {
    .\.venv\Scripts\Activate.ps1
}
python -c "import app.main as m; from pathlib import Path; print('app.main file:', Path(m.__file__).resolve())"
Write-Host "Starting uvicorn on 0.0.0.0:8001 ..."
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8001
