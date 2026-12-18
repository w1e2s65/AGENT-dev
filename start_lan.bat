@echo off
rem ============================================================
rem  团队局域网联调一键启动（V2.2.2）
rem  - 默认使用独立演示数据库 stdmaterial_demo（避免误操作真实库）
rem  - 对外监听 0.0.0.0，强制开启鉴权，使用随机签名密钥
rem  - 端口默认 8002（可用 STD_BIND_PORT / STD_LAN_PORT 覆盖）
rem  - 自动识别本机局域网 IPv4 地址；多网卡时列出候选，可用 STD_LAN_IP 指定
rem ============================================================
chcp 65001 >nul
title 标准物质台账系统 - 团队联调环境(8002)
cd /d "%~dp0"
setlocal EnableDelayedExpansion

set "DEMODB=%STD_DEMO_DB_NAME%"
if "%DEMODB%"=="" set "DEMODB=stdmaterial_demo"
set "STD_DEMO_DB_NAME=%DEMODB%"

echo ==========================================
echo   杭州市质科院标准物质台账系统 - 团队联调
echo ==========================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo [失败] 没有检测到 Python，请先安装 Python 3.10+。
    goto :end_err
)
if not exist ".venv\Scripts\python.exe" (
    echo [1/5] 正在创建项目虚拟环境...
    python -m venv .venv
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi, pymysql, dotenv, multipart" >nul 2>&1
if errorlevel 1 (
    echo        正在安装依赖...
    "%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --quiet
)

rem ---- 数据库密码（优先 .env，其次交互输入）----
set "PWD="
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
        if "%%a"=="STD_DB_PASSWORD" set "PWD=%%b"
    )
)
if not defined PWD set /p PWD=请输入本机 MySQL 的 root 密码:
set "STD_DB_PASSWORD=%PWD%"

rem ---- 局域网 IPv4 识别 ----
echo 正在识别本机局域网 IPv4 地址...
set "LANIP="
for /f "delims=" %%i in ('"%PY%" scripts\detect_lan_ip.py') do (
    if not defined LANIP set "LANIP=%%i"
    echo    候选局域网IP：%%i
)
if defined STD_LAN_IP set "LANIP=%STD_LAN_IP%"
if not defined LANIP (
    echo [警告] 未检测到局域网 IPv4（可能未联网或仅回环），将仅以 127.0.0.1 提供服务。
    set "LANIP=127.0.0.1"
)

rem ---- 端口 ----
set "PORT=%STD_BIND_PORT%"
if "%PORT%"=="" set "PORT=%STD_LAN_PORT%"
if "%PORT%"=="" set "PORT=8002"

echo [2/5] 正在初始化/检查演示库 + V2.2真实档案导入/修复（幂等）...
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

rem ---- 鉴权 + 跨域（联调必须鉴权；不允许携带凭证时无条件开放所有来源）----
for /f %%s in ('powershell -NoProfile -Command "[guid]::NewGuid().ToString('N')"') do set "STD_AUTH_SECRET=%%s"
if not defined STD_CORS_ORIGINS (
    set "STD_CORS_ORIGINS=http://127.0.0.1:%PORT%,http://localhost:%PORT%,http://%LANIP%:%PORT%"
)
set "STD_ENV=lan"
set "STD_AUTH_ENABLED=1"
set "STD_BIND_HOST=0.0.0.0"
set "STD_INCLUDE_DEMO_DATA=1"
set "STD_ALERTS_SCHEDULER=1"
set "HCURL=http://127.0.0.1:%PORT%/api/health"

"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env lan --check-only
set "HC=%errorlevel%"
if "%HC%"=="0" (
    echo 联调后端已在运行，直接打开接口文档。
    start http://%LANIP%:%PORT%/docs
    goto :end
)
if "%HC%"=="2" (
    echo [失败] 端口 %PORT% 已被其它程序占用（见上方提示），请更换端口或关闭占用程序后重试。
    goto :end_err
)

echo [3/5] 正在启动联调后端（http://0.0.0.0:%PORT%，强制鉴权）...
if not exist logs mkdir logs
start /b "" "%PY%" -m uvicorn app.main:app --host 0.0.0.0 --port %PORT% >> "logs\lan_%PORT%.log" 2>&1
"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env lan
if errorlevel 1 (
    echo [失败] 联调后端未能在限定时间内就绪，请查看 logs\lan_%PORT%.log 排查。
    goto :end_err
)
start http://%LANIP%:%PORT%/docs

echo.
echo ================================================
echo   杭州市质科院标准物质管理系统
echo   团队联调环境启动成功
echo.
echo   运行环境：团队联调（STD_ENV=lan，强制鉴权）
echo   数据库：独立演示数据库 stdmaterial_demo
echo   身份认证：已开启（演示账号见 docs/比赛演示数据说明.md）
echo   后端地址：http://%LANIP%:%PORT%
echo   接口文档：http://%LANIP%:%PORT%/docs
echo   健康检查：http://%LANIP%:%PORT%/api/health
echo   本机访问：http://127.0.0.1:%PORT%
echo   跨域来源：%STD_CORS_ORIGINS%
echo   启动日志：logs\lan_%PORT%.log
echo ================================================
echo.
echo 提示：若多网卡选错 IP，可用环境变量 STD_LAN_IP 指定后重新运行。
echo       防火墙放行：如队友无法访问，请手动放行 %PORT% 端口（本脚本不修改防火墙）。
goto :end

:end_err
echo.
echo [已停止] 联调环境启动失败，已安全退出（真实库不受影响）。
:end
set "IS_REDIR=False"
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Console]::IsInputRedirected"') do set "IS_REDIR=%%i"
if /i not "%IS_REDIR%"=="True" (
    echo.
    pause >nul
)
endlocal
