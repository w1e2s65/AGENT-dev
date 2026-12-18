# 标准物质智能台账系统 —— 数据后端（V2.4.0）

一个小型比赛协作仓库。团队主要借助 AI 完成开发，原则：**简单、清楚、稳定推进**。

## 目录（每块已标名）

| 目录 | 名称 / 用途 |
|---|---|
| `app/` | ① 系统代码（FastAPI 后端：15 组接口 + 9 个服务模块） |
| `docs/` | ② 文档（API 对接、数据库结构、部署自检、前端/Agent 对接等） |
| `data/` | ③ 脱敏/示例数据（演示种子数据、示例导入 SQL） |
| `scripts/` | ④ 脚本（启动/初始化/导入/修复/打包） |
| `tests/` | ⑤ 测试（123 项自动化测试） |
| `migrations/` | 数据库迁移（001~010，代码类） |
| `schema.sql` | 建表脚本 |

根目录另含：`teammate_setup.bat`（一键安装）、`start.bat`（真实库）、`start_demo.bat`（演示库）、
`start_lan.bat`（联调）、`requirements.txt`、`.env.example`、`.gitignore`。

## 运行方式

1. 装 Python 3.10+（勾 Add to PATH）、装 MySQL 8。
2. 双击 `teammate_setup.bat` 或 `start_demo.bat`。
   - 演示环境（`start_demo.bat`）**不需要真实证书**，跑独立演示库（8002），账号 admin/admin123。
   - 真实库导入需要真实证书原件（放仓库外，单独提供）。
3. 接口文档：`http://127.0.0.1:8000/docs`；健康检查：`/api/health`。

## 协作规范

- 顶层目录保持精简，优先使用 `app/ docs/ data/ scripts/ tests/`。
- 提交内容适合公开分享；**密钥、真实业务数据、大型文件保存在仓库之外**。
- 见 `docs/团队协作规范.md`。

> 注：本包只含源码与文档；真实证书原件、离线依赖包等大/敏感文件不在此包内，另行提供。
