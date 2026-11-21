@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [AICU] 找不到虚拟环境 .venv
    echo        请先执行:
    echo          python -m venv .venv
    echo          .venv\Scripts\python.exe -m pip install -r requirements.txt
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo [AICU] 找不到前端产物 frontend\dist，正在构建...
    pushd frontend
    call npm install || goto :fail
    call npm run build || goto :fail
    popd
)

if "%PORT%"=="" set PORT=8080
echo [AICU] 启动服务: http://127.0.0.1:%PORT%
echo [AICU] 关闭窗口或按 Ctrl+C 停止
start "" http://127.0.0.1:%PORT%
".venv\Scripts\python.exe" main.py
goto :eof

:fail
popd
echo [AICU] 前端构建失败，请检查 Node.js / npm 是否可用。
pause
exit /b 1
