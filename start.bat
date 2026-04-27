@echo off
chcp 65001 >nul
title PersonalFinance Launcher
cd /d "%~dp0"

echo ============================================
echo   PersonalFinance 一键启动
echo ============================================
echo.

REM --- 检查前端依赖，缺失则自动安装 ---
if not exist "frontend\node_modules" (
    echo [前端] 未发现 node_modules，正在执行 npm install...
    pushd frontend
    call npm install
    if errorlevel 1 (
        popd
        echo.
        echo [错误] 前端依赖安装失败，请检查 Node.js 环境与网络
        pause
        exit /b 1
    )
    popd
    echo.
)

REM --- 启动后端 (新窗口) ---
echo [启动] 后端 FastAPI   http://127.0.0.1:8000
start "PersonalFinance Backend" cmd /k "cd /d %~dp0backend && python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"

REM 给后端 2 秒做初始化，避免前端先打开浏览器报错
timeout /t 2 /nobreak >nul

REM --- 启动前端 (新窗口) ---
echo [启动] 前端 Vite      http://localhost:5173
start "PersonalFinance Frontend" cmd /k "cd /d %~dp0frontend && npm run dev"

echo.
echo ============================================
echo   服务已在两个独立窗口启动
echo.
echo   前端页面:  http://localhost:5173
echo   API 文档:  http://127.0.0.1:8000/docs
echo.
echo   关闭对应窗口即可停止服务
echo ============================================
echo.
pause
