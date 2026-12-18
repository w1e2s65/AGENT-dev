@echo off
rem 一键启动（后端负责人本机，V2.2.2）：MySQL 服务 + 增量迁移 + V2.2真实档案导入/修复
rem + 数据质量摘要 + 本机启动(127.0.0.1) + HTTP 健康检查 + 打开文档
rem 目标库默认 stdmaterial（可 STD_DB_NAME 覆盖）；密码/鉴权密钥从 .env 或环境变量读取。

chcp 65001 >nul

cd /d "%~dp0"
setlocal EnableDelayedExpansion
if "%STD_DB_NAME%"=="" set "STD_DB_NAME=stdmaterial"

rem ---- 第 1 步：MySQL 服务（已在运行则无需管理员）----
sc query MySQL | find "RUNNING" >nul
if errorlevel 1 (
    net session >nul 2>&1
    if errorlevel 1 (
        echo 需要管理员权限来启动 MySQL 服务，正在申请...
        powershell -Command "Start-Process '%~f0' -Verb RunAs"
        exit /b
    )
    echo [1/6] 正在启动 MySQL 服务...
    net start MySQL
) else (
    echo [1/6] MySQL 服务已在运行
)

rem ---- 第 2 步：虚拟环境 ----
if not exist ".venv\Scripts\python.exe" (
    echo [2/6] 正在创建项目虚拟环境...
    python -m venv .venv
    if errorlevel 1 (
        echo [失败] 创建虚拟环境失败。
        goto :end_err
    )
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -c "import fastapi" >nul 2>&1
if errorlevel 1 (
    echo        正在安装依赖...
    "%PY%" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple --quiet
)
echo [2/6] 虚拟环境就绪

rem ---- 第 3 步：增量迁移（幂等）----
echo [3/6] 正在检查数据库版本并增量升级（目标库：%STD_DB_NAME%）...
"%PY%" migrations\migrate.py
if errorlevel 1 (
    echo [失败] 数据库升级出错，请查看上方报错。
    goto :end_err
)

rem ---- 第 4 步：V2.2 真实档案导入 + 专项修复（幂等，标记后跳过）----
echo [4/6] 正在核对真实档案并执行 V2.2 修复（幂等，已完成则跳过）...
"%PY%" scripts\ensure_v22.py
if errorlevel 1 (
    echo [失败] 真实档案导入/V2.2修复出错，请查看上方报错。
    goto :end_err
)

rem ---- 第 5 步：数据质量检查（只读）----
echo [5/6] 数据质量检查（只读）...
"%PY%" scripts\check_data_quality.py

rem ---- 第 6 步：启动（本机 127.0.0.1，端口 8000）+ 健康检查 ----
set "STD_ENV=development"
set "STD_BIND_HOST=127.0.0.1"
set "PORT=8000"
set "HCURL=http://127.0.0.1:%PORT%/api/health"

"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV% --check-only
set "HC=%errorlevel%"
if "%HC%"=="0" (
    echo 后端已在运行，直接打开接口文档。
    start http://127.0.0.1:%PORT%/docs
    goto :end
)
if "%HC%"=="2" (
    echo [失败] 端口 %PORT% 已被其它程序占用（见上方提示），请更换端口或关闭占用程序后重试。
    goto :end_err
)

echo [6/6] 正在启动后端服务（http://127.0.0.1:%PORT%）...
if not exist logs mkdir logs
start /b "" "%PY%" -m uvicorn app.main:app --host 127.0.0.1 --port %PORT% >> "logs\backend_%PORT%.log" 2>&1
"%PY%" scripts\wait_for_backend.py "%HCURL%" --expect-service stdmaterial-backend --expect-env %STD_ENV%
if errorlevel 1 (
    echo [失败] 后端未能在限定时间内就绪，请查看 logs\backend_%PORT%.log 排查。
    goto :end_err
)
start http://127.0.0.1:%PORT%/docs

echo.
echo 启动完成！接口文档：http://127.0.0.1:%PORT%/docs
echo 健康检查：%HCURL%
echo 目标数据库：%STD_DB_NAME%　启动日志：logs\backend_%PORT%.log
goto :end

:end_err
echo.
echo [已停止] 上面步骤失败，已安全退出。
:end
set "IS_REDIR=False"
for /f "delims=" %%i in ('powershell -NoProfile -Command "[Console]::IsInputRedirected"') do set "IS_REDIR=%%i"
if /i not "%IS_REDIR%"=="True" (
    echo.
    pause >nul
)
endlocal
