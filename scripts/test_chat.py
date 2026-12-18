# -*- coding: utf-8 -*-
import json, urllib.request, pathlib

BASE = "http://127.0.0.1:8002"
OUT = []
def p(*a):
    OUT.append(" ".join(str(x) for x in a))

def req(path, body=None, token=None):
    r = urllib.request.Request(BASE+path, method="POST" if body is not None else "GET")
    r.add_header("Content-Type", "application/json")
    if token: r.add_header("Authorization", "Bearer "+token)
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    try:
        with urllib.request.urlopen(r, data=data, timeout=30) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or "{}")

_, login = req("/api/auth/login", {"username": "admin", "password": "admin123"})
token = login["token"]
p("login ok:", login.get("username"))

questions = [
    "气相色谱仪检定项目 1 明天能不能做？",
    "查一下 GBW(E) 130102 的批次和有效期",
    "现在有哪些物质库存不足？",
    "给我一份采购建议",
    "30 天内有哪些批次要过期？",
    "查 GBW(E) 130103 甲基对硫磷的使用记录和追溯链",
    "我要领用 1 瓶异辛烷中正十六烷，帮我推荐批次并出库",
    "配套设备的校准/检定状态都正常吗？",
    "今天午饭吃什么",
]
for q in questions:
    code, res = req("/api/agent/chat",
                    {"messages":[{"role":"user","content":q}],"user_text":q}, token)
    p("="*60)
    p("Q:", q)
    p("code:", code)
    if code != 200:
        p("ERR:", res); continue
    p("text:", res.get("text"))
    p("tools:", [(t.get("name"), t.get("ok")) for t in res.get("tools") or []])
    if res.get("confirm"): p("confirm:", res["confirm"])

# guest 权限用例
_, g = req("/api/auth/login", {"username": "guest", "password": "view123"})
code, res = req("/api/agent/chat",
    {"messages":[{"role":"user","content":"我要领用 1 瓶异辛烷中正十六烷"}],
     "user_text":"我要领用 1 瓶异辛烷中正十六烷"}, g["token"])
p("="*60)
p("Q(guest): 我要领用 1 瓶异辛烷中正十六烷 | code:", code)
p("text:", res.get("text")); p("confirm:", res.get("confirm"))

pathlib.Path(r"D:\Desktop\agent\zip\test_result.txt").write_text("\n".join(OUT), encoding="utf-8")
