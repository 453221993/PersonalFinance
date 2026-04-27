@echo off
chcp 65001 >nul
title PersonalFinance Stopper
cd /d "%~dp0"

echo ============================================
echo   PersonalFinance 一键停止
echo ============================================
echo.

powershell -NoProfile -ExecutionPolicy Bypass -Command "& { $stopped = @(); Get-NetTCPConnection -State Listen -LocalPort 8000,5173 -ErrorAction SilentlyContinue | ForEach-Object { try { $proc = Get-Process -Id $_.OwningProcess -ErrorAction Stop; if ($stopped -notcontains $proc.Id) { Write-Host ('[停止] 端口 ' + $_.LocalPort + '  ' + $proc.ProcessName + '  PID=' + $proc.Id); Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue; $stopped += $proc.Id } } catch {} }; Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'python.exe' -and $_.CommandLine -like '*uvicorn*app.main*') -or ($_.Name -eq 'node.exe' -and $_.CommandLine -like '*vite*') } | ForEach-Object { if ($stopped -notcontains $_.ProcessId) { Write-Host ('[停止] 残留进程 ' + $_.Name + '  PID=' + $_.ProcessId); Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue; $stopped += $_.ProcessId } }; if ($stopped.Count -eq 0) { Write-Host '未发现运行中的服务 (8000 / 5173 已空闲)' } else { Write-Host ('共清理 ' + $stopped.Count + ' 个进程') } }"

echo.
pause
