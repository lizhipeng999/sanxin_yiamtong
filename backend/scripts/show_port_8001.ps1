# 查看当前占用 8001 的进程（排查：浏览器 404 但本仓库应有路由时，多为连错进程）
Write-Host "=== TCP 8001 LISTEN ===" -ForegroundColor Cyan
Get-NetTCPConnection -LocalPort 8001 -State Listen -ErrorAction SilentlyContinue | ForEach-Object {
    $pid = $_.OwningProcess
    $p = Get-Process -Id $pid -ErrorAction SilentlyContinue
    Write-Host "PID=$pid | Process=$($p.ProcessName) | Path=$($p.Path)"
}
