# -*- coding: utf-8 -*-
"""后端健康检查轮询（仅 Python 标准库，供一键 BAT 调用，替代固定 timeout 等待）。

用法：
    python scripts/wait_for_backend.py <url> [--expect-service stdmaterial-backend]
        [--expect-env development] [--check-only] [--timeout 60] [--interval 1]

返回码：
    0   服务健康（HTTP 200 且数据库 ok，且 service/env 匹配）
    1   超时仍未就绪 / 最终未就绪
    2   端口已被“其它服务”占用（HTTP 200 但 service/env 不匹配，或非 200 响应）
    3   当前不可达（连接被拒绝等）——配合 --check-only 表示“尚未启动，可开始启动”
    4   参数错误

设计要点：
    - 用 urllib 轮询，绝不读取/依赖标准输入（兼容管道、重定向运行）。
    - 校验 HTTP 状态码==200 且返回体 database=="ok"、service 匹配；
      --expect-env 用于区分真实/演示环境，避免误判“其它返回 200 的服务”为本项目。
    - 不输出、不采集任何密码/连接串；仅输出状态摘要。
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

DEFAULT_SERVICE = "stdmaterial-backend"

# 健康检查固定访问本机回环地址，禁用系统代理（避免被本机/系统代理拦截或误报）
_NO_PROXY_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _once(url: str, timeout: int) -> tuple[int, str, dict]:
    """返回 (code, message, body_dict)。code: 0=ok, 2=错误响应/占用, 3=不可达"""
    try:
        with _NO_PROXY_OPENER.open(url, timeout=timeout) as resp:
            code = resp.getcode()
            body = resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return 2, f"HTTP {e.code}（端口有响应但不是健康就绪）", {}
    except urllib.error.URLError as e:
        return 3, f"连接失败：{e.reason}", {}
    except Exception as e:  # noqa: BLE001
        return 3, f"连接异常：{e}", {}
    if code != 200:
        return 2, f"HTTP {code}（非 200）", {}
    try:
        data = json.loads(body)
    except ValueError:
        return 2, "响应不是 JSON（端口可能被其它程序占用）", {}
    return 0, "ok", data


def check_health(url: str, expect_service: str, expect_env: str | None,
                 timeout: int, interval: int, check_only: bool) -> int:
    """核心检查逻辑，返回退出码（0 就绪/1 超时/2 占用或异常/3 未启动仅探测）。"""
    deadline = time.time() + max(1, timeout)
    while True:
        code, msg, data = _once(url, timeout=5)
        if code == 0:
            svc = data.get("service")
            env = data.get("env")
            db = data.get("database")
            if svc != expect_service:
                print(f"[失败] 端口 {url} 被其它服务占用：返回 service={svc!r}，不是本项目 {expect_service!r}。"
                      "请勿强杀其它程序，请更换端口或关闭占用程序后重试。")
                return 2
            if expect_env and env != expect_env:
                print(f"[失败] 环境不匹配：健康检查 env={env!r}，期望 {expect_env!r}。"
                      "端口可能被本项目的另一环境占用（真实/演示混用），请确认端口配置。")
                return 2
            if db != "ok":
                print("[失败] 服务已启动但数据库连接异常（database!=ok）。请检查数据库是否可用。")
                return 2
            print(f"[健康] {url} 就绪：service={svc} version={data.get('version')} "
                  f"env={env} database={db}")
            return 0
        if check_only:
            if code == 3:
                print(f"[探测] {url} 尚未就绪（{msg}），可启动服务。")
                return 3
            print(f"[失败] {url} 异常：{msg}")
            return 2
        if time.time() >= deadline:
            print(f"[失败] 等待 {timeout} 秒后 {url} 仍未就绪：{msg}")
            print("       请查看启动日志（logs/backend_*.log 或任务栏后端窗口）排查：")
            print("       1) MySQL 是否启动、STD_DB_* 是否正确；2) 端口是否被占用；3) 依赖是否完整。")
            return 1
        time.sleep(max(0.1, interval))
    return 1


def main() -> int:
    ap = argparse.ArgumentParser(description="后端健康检查轮询")
    ap.add_argument("url", help="健康检查地址，如 http://127.0.0.1:8000/api/health")
    ap.add_argument("--expect-service", default=DEFAULT_SERVICE)
    ap.add_argument("--expect-env", default=None, help="期望环境：development/demo/lan/production")
    ap.add_argument("--check-only", action="store_true", help="只探测一次：已健康=0，未启动=3，被占用=2")
    ap.add_argument("--timeout", type=int, default=int(os.getenv("WAIT_BACKEND_TIMEOUT", "60")))
    ap.add_argument("--interval", type=int, default=1)
    args = ap.parse_args()
    return check_health(args.url, args.expect_service, args.expect_env,
                        args.timeout, args.interval, args.check_only)


if __name__ == "__main__":
    sys.exit(main())
