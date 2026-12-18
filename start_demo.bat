@echo off
rem ============================================================
rem  比赛演示环境一键启动（V2.2.2，独立演示库 stdmaterial_demo，端口 8002）
rem  流程：初始化演示库 -> 增量迁移 -> V2.2真实档案导入/修复(幂等)
rem        -> 数据质量摘要 -> 本机启动(127.0.0.1) + 强制鉴权 -> 健康检查
rem  演示库与真实库完全隔离；重置演示库：.venv\Scripts\python scripts\init_demo.py --reset
rem ============================================================
chcp 65001 >nul
title 标准物质台账系统 - 比赛演示环境(8002)
cd /d "%~dp0"
setlocal EnableDelayedExpansion

set "DEMODB=%STD_DEMO_DB_NAME%"
if "%DEMODB%"=="" set "DEMODB=stdmaterial_demo"
set "STD_DEMO_DB_NAME=%DEMODB%"

echo ==========================================
echo   标准物质台账系统 - 比赛演示环境 V2.2.2
echo   独立演示库：%DEMODB%（端口 8002，强制鉴权）
echo ==========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [失败] 没有检测到 Python，请先安装 Python 3.10+。
    goto :end_err
)
if not exist ".venv\Scripts\python.exe" (
    echo [1/4] 正在创建项目虚拟环境...
    python -m venv .venv
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi, pymysql, dotenv, multipart" >nul 2>&1
if errorlevel 1 (
    echo        正在安装依赖...
    "%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --quiet
)

rem ---- 数据库密码（优先 .env，其次交互输入；经环境变量传递）----
set "PWD="
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
        if "%%a"=="STD_DB_PASSWORD" set "PWD=%%b"
    )
)
if not defined PWD set /p PWD=请输入本机 MySQL 的 root 密码:

echo [2/4] 正在初始化/检查演示库 + V2.2真实档案导入/修复（幂等）...
set "STD_DB_PASSWORD=%PWD%"
set "STD_DB_NAME=%DEMODB%"
"%PY%" scripts\init_demo.py
if errorlevel 1 (
    echo [失败] 演示库初始化出错（真实业务库不受影响）。
    goto :end_err
)
"%PY%" migrations\migrate.py
if errorlevel 1 (
    echo [失败] 演示库增量迁移出错。
    goto :end_err
)
"%PY%" scripts\ensure_v22.py
if errorlevel 1 (
    echo [失败] 演示库 V2.2 修复出错。
    goto :end_err
)

rem ---- 随机签名密钥 + 启动（本机 127.0.0.1，强制鉴权）----
for /f %%s in ('powershell -NoProfile -Command "[guid]::NewGuid().ToString('N')"') do set "STD_AUTH_SECRET=%%s"
set "STD_ENV=development"
set "STD_AUTH_ENABLED=1"
set "STD_BIND_HOST=127.0.0.1"
set "STD_INCLUDE_DEMO_DATA=1"
set "STD_ALERTS_SCHEDULER=1"
set "PORT=8002"
set "HCURL=http://127.0.0.1:%PORT%/api/health"

"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV% --check-only
set "HC=%errorlevel%"
if "%HC%"=="0" (
    echo 演示后端已在运行，直接打开接口文档。
    start http://127.0.0.1:%PORT%/docs
    goto :end
)
if "%HC%"=="2" (
    echo [失败] 端口 %PORT% 已被其它程序占用（见上方提示），请更换端口或关闭占用程序后重试。
    goto :end_err
)

echo [3/4] 正在启动演示后端（http://127.0.0.1:%PORT%，强制鉴权）...
if not exist logs mkdir logs
start /b "" "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% >> "logs\demo_%PORT%.log" 2>&1
"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV%
if errorlevel 1 (
    echo [失败] 演示后端未能在限定时间内就绪，请查看 logs\demo_%PORT%.log 排查。
    goto :end_err
)
start http://127.0.0.1:%PORT%/docs

echo.
echo ==========================================
echo   演示环境启动完成！
echo   Swagger：http://127.0.0.1:%PORT%/docs
echo   健康检查：%HCURL%
echo   演示账号：admin/xiaowang/guest（见 docs/比赛演示数据说明.md）
echo   重置演示库：.venv\Scripts\python scripts\init_demo.py --reset
echo   团队联调（对外监听）请使用 start_lan.bat。
echo ==========================================
goto :end

:end_err
echo.
echo [已停止] 演示环境启动失败，已安全退出（真实库不受影响）。
:end
set "IS_REDIR=False"
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Console]::IsInputRedirected"') do set "IS_REDIR=%%i"
if /i not "%IS_REDIR%"=="True" (
    echo.
    pause >nul
)
endlocal
