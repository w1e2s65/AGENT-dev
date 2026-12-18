# -*- coding: utf-8 -*-
"""检测本机局域网 IPv4 地址（仅 Python 标准库）。

输出每行一个候选 IP（第一行为首选）。排除回环 127.*、APIPA 169.254.*、0.0.0.0。
供 start_lan.bat 识别联调地址；无局域网时无输出（调用方回退 127.0.0.1）。
"""
import socket
import sys


def candidates():
    seen: set[str] = set()
    order: list[str] = []
    for family, _socktype, _proto, _canon, sockaddr in socket.getaddrinfo(
            socket.gethostname(), None, socket.AF_INET):
        ip = sockaddr[0]
        if ip in seen:
            continue
        if ip.startswith("127.") or ip.startswith("169.254.") or ip == "0.0.0.0":
            continue
        seen.add(ip)
        order.append(ip)
    # 优先内网段
    order.sort(key=lambda ip: 0 if ip.startswith(("192.168.", "10.", "172.")) else 1)
    return order


def main() -> int:
    ips = candidates()
    if ips:
        print("\n".join(ips))
    return 0


if __name__ == "__main__":
    sys.exit(main())
