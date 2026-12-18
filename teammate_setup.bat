@echo off
rem ============================================================
rem  队友一键脚本（V2.2.2）
rem  流程：检查 Python/MySQL -> 输一次 MySQL 密码(经环境变量传递，不打印)
rem        -> 项目虚拟环境+依赖 -> 建库/增量迁移
rem        -> V2.2真实档案导入+专项修复(幂等, 标记后跳过)
rem        -> 数据质量摘要 -> 本机启动(127.0.0.1) -> HTTP健康检查 -> 打开文档
rem  目标库默认 stdmaterial；可用环境变量 STD_DB_NAME 覆盖（测试/演练，防误操作真实库）。
rem  本脚本为“本地单机开发”配置：默认监听 127.0.0.1、可关闭鉴权。
rem  团队联调（对外监听+强制鉴权）请使用 start_lan.bat。
rem ============================================================
chcp 65001 >nul
title 标准物质台账系统 - 一键脚本
cd /d "%~dp0"
setlocal EnableDelayedExpansion

set "DBNAME=%STD_DB_NAME%"
if "%DBNAME%"=="" set "DBNAME=stdmaterial"

echo ==========================================
echo   标准物质台账系统 - 数据后端一键脚本 V2.2.2
echo   目标数据库：%DBNAME%
echo ==========================================
echo.

rem ---- 第 0 步：检查 Python ----
python --version >nul 2>&1
if errorlevel 1 (
    echo [失败] 没有检测到 Python！请先安装 Python 3.10+ 并勾选 Add to PATH。
    goto :end_err
)
echo [1/8] Python 正常

rem ---- 第 1 步：找 mysql.exe ----
set "MYSQL="
where mysql >nul 2>&1
if not errorlevel 1 set "MYSQL=mysql"
if not defined MYSQL if exist "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe" set "MYSQL=C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
if not defined MYSQL if exist "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe" set "MYSQL=C:\Program Files\MySQL\MySQL Server 8.4\bin\mysql.exe"
if not defined MYSQL if exist "C:\Program Files\MySQL\MySQL Server 9.0\bin\mysql.exe" set "MYSQL=C:\Program Files\MySQL\MySQL Server 9.0\bin\mysql.exe"
if not defined MYSQL if exist "D:\MySQL\bin\mysql.exe" set "MYSQL=D:\MySQL\bin\mysql.exe"
if not defined MYSQL (
    echo [失败] 没有找到 MySQL！请先安装 MySQL 8.x 并确保 mysql.exe 在 PATH 或默认安装目录。
    goto :end_err
)
echo [2/8] 找到 MySQL：%MYSQL%

rem ---- 第 2 步：输密码并测试连接（经环境变量传递，不在命令行暴露密码）----
:askpwd
set "PWD="
set /p PWD=请输入本机 MySQL 的 root 密码:
if not defined PWD (
    echo 密码不能为空，请重新输入。
    echo.
    goto askpwd
)
set "MYSQL_PWD=%PWD%"
"%MYSQL%" -u root -e "SELECT 1;" >nul 2>&1
if errorlevel 1 (
    echo 密码不对或连不上，请重新输入。
    echo.
    goto askpwd
)
set "STD_DB_PASSWORD=%PWD%"
echo [3/8] 数据库连接正常

rem ---- 第 3 步：虚拟环境 + 依赖 ----
if not exist ".venv\Scripts\python.exe" (
    echo [4/8] 正在创建项目虚拟环境 .venv（首次约 1 分钟）...
    python -m venv .venv
    if errorlevel 1 (
        echo [失败] 创建虚拟环境失败。
        goto :end_err
    )
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi, uvicorn, sqlalchemy, pymysql, pydantic, multipart, dotenv" >nul 2>&1
if errorlevel 1 (
    rem 优先使用本地离线依赖包（wheelhouse-runtime + requirements-offline.txt），无网也能装
    if exist "wheelhouse-runtime" if exist "requirements-offline.txt" (
        echo        正在用本地离线依赖包安装（无需联网）...
        "%PY%" -m pip install --no-index --find-links wheelhouse-runtime -r requirements-offline.txt --quiet
        if errorlevel 1 (
            echo [失败] 离线依赖安装出错，请检查离线依赖包是否完整。
            goto :end_err
        )
    ) else (
        echo        正在联网安装 Python 依赖（清华镜像）...
        "%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --quiet
        if errorlevel 1 (
            echo [失败] 依赖安装出错，请检查网络后重试（或提供离线依赖包）。
            goto :end_err
        )
    )
)
echo [4/8] 虚拟环境与依赖就绪

rem ---- 第 4 步：建库（全新）或增量迁移（已有）----
"%MYSQL%" -u root -e "USE `%DBNAME%`;" >nul 2>&1
if errorlevel 1 (
    echo [5/8] 首次使用，正在创建数据库 %DBNAME% ...
    "%MYSQL%" -u root -e "CREATE DATABASE IF NOT EXISTS `%DBNAME%` DEFAULT CHARACTER SET utf8mb4 DEFAULT COLLATE utf8mb4_unicode_ci;"
    if errorlevel 1 (
        echo [失败] 创建数据库出错。
        goto :end_err
    )
    "%PY%" scripts\apply_schema.py
    if errorlevel 1 (
        echo [失败] 建库建表出错，请查看上方报错。
        goto :end_err
    )
) else (
    echo [5/8] 数据库 %DBNAME% 已存在，执行增量迁移（版本管理、可重复执行）...
)
"%PY%" migrations\migrate.py
if errorlevel 1 (
    echo [失败] 数据库增量升级出错，请查看上方报错（不会清空已有数据）。
    goto :end_err
)

rem ---- 第 5 步：V2.2 真实档案导入 + 专项修复（幂等，标记后跳过）----
echo [6/8] 正在核对并导入真实档案、执行 V2.2 专项修复（幂等，已完成则跳过）...
"%PY%" scripts\ensure_v22.py
if errorlevel 1 (
    echo [失败] 真实档案导入/V2.2修复出错，请查看上方报错（已导入数据不会被破坏，可重跑）。
    goto :end_err
)

rem ---- 第 6 步：数据质量检查（只读；P0 不静默忽略）----
echo [7/8] 数据质量检查（只读）...
"%PY%" scripts\check_data_quality.py
if errorlevel 1 (
    echo [失败] 数据质量检查脚本异常。
    goto :end_err
)

rem ---- 第 7 步：启动后端（本机 127.0.0.1，端口 8000）+ 健康检查 ----
set "STD_ENV=development"
set "STD_BIND_HOST=127.0.0.1"
set "STD_BIND_PORT=8000"
set "PORT=8000"
set "HCURL=http://127.0.0.1:%PORT%/api/health"

rem 重复启动探测
"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV% --check-only
set "HC=%errorlevel%"
if "%HC%"=="0" (
    echo.
    echo 后端已在运行（%HCURL%），直接打开接口文档。
    start http://127.0.0.1:%PORT%/docs
    goto :end
)
if "%HC%"=="2" (
    echo [失败] 端口 %PORT% 已被其它程序占用（见上方提示），请更换端口或关闭占用程序后重试。
    goto :end_err
)

echo [8/8] 正在启动后端服务（http://127.0.0.1:%PORT%）...
if not exist logs mkdir logs
start /b "" "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% >> "logs\backend_%PORT%.log" 2>&1
"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV%
if errorlevel 1 (
    echo [失败] 后端未能在限定时间内就绪，请查看 logs\backend_%PORT%.log 排查。
    goto :end_err
)
start http://127.0.0.1:%PORT%/docs

echo.
echo ==========================================
echo   启动完成！
echo   接口文档：http://127.0.0.1:%PORT%/docs
echo   健康检查：%HCURL%
echo   目标数据库：%DBNAME%
echo   启动日志：logs\backend_%PORT%.log
echo   说明：当前为“本机开发”配置（127.0.0.1、默认关闭鉴权）。
echo   团队联调请运行 start_lan.bat（对外监听 + 强制鉴权 + 独立演示库）。
echo ==========================================
goto :end

:end_err
echo.
echo [已停止] 上面步骤失败，已安全退出（未启动服务、未破坏已有数据）。
:end
rem 交互式（双击）时停留查看；非交互式（管道/重定向）时直接结束
set "IS_REDIR=False"
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Console]::IsInputRedirected"') do set "IS_REDIR=%%i"
if /i not "%IS_REDIR%"=="True" (
    echo.
    pause >nul
)
endlocal
