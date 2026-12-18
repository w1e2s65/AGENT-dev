"""集中配置：环境变量 + 可选 .env（正式部署用环境变量，不含硬编码密钥）。

优先级：环境变量 > .env > 默认值。
生产环境强制要求显式密钥与鉴权开关，避免误用本地演示配置上线。
"""
import os
import secrets
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # python-dotenv 未安装时直接跳过（依赖清单里已含）
    load_dotenv = None

BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv is not None:
    for candidate in (BASE_DIR / ".env", BASE_DIR / ".env.local"):
        if candidate.exists():
            load_dotenv(candidate)
            break

ENV = os.getenv("STD_ENV", "development").strip().lower()  # development / test / production


def _bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


class Settings:
    env = ENV
    demo_mode = _bool("STD_DEMO_MODE", ENV != "production")

    # ---- 数据库 ----
    db_host = os.getenv("STD_DB_HOST", "127.0.0.1")
    db_port = os.getenv("STD_DB_PORT", "3306")
    db_user = os.getenv("STD_DB_USER", "root")
    db_password = os.getenv("STD_DB_PASSWORD", "")
    db_name = os.getenv("STD_DB_NAME", "stdmaterial")
    db_pool_size = _int("STD_DB_POOL_SIZE", 10)
    db_max_overflow = _int("STD_DB_MAX_OVERFLOW", 20)

    # ---- 最小取样量校验（领用/扣减时）----
    # 1=低于证书最小取样量时直接阻断（400）；默认 0 仅提示不阻断
    min_sample_enforce = _bool("STD_MIN_SAMPLE_ENFORCE", False)

    # ---- 监听与跨域 ----
    bind_host = os.getenv("STD_BIND_HOST", "127.0.0.1")
    bind_port = os.getenv("STD_BIND_PORT", "8000")
    cors_origins = [o.strip() for o in os.getenv("STD_CORS_ORIGINS", "*").split(",") if o.strip()]

    # ---- 鉴权 ----
    auth_enabled = _bool("STD_AUTH_ENABLED", False)
    auth_secret = os.getenv("STD_AUTH_SECRET", "")
    token_hours = _int("STD_TOKEN_HOURS", 12)

    # ---- 附件 ----
    attachment_dir = Path(os.getenv("STD_ATTACHMENT_DIR", str(BASE_DIR / "attachments")))
    max_upload_mb = _int("STD_MAX_UPLOAD_MB", 50)

    # ---- 预警调度 ----
    scheduler_enabled = _bool("STD_ALERTS_SCHEDULER", True)
    alert_check_time = os.getenv("STD_ALERT_CHECK_TIME", "08:30")  # 每日检查时间 HH:MM

    # ---- Agent 智能助手（/api/agent/chat）----
    # OpenAI 兼容接口（DeepSeek/通义/官方 OpenAI 均可，填齐三项才启用 LLM 引擎，
    # 否则走内置规则引擎兜底，演示不受影响）
    agent_llm_base_url = os.getenv("STD_AGENT_LLM_BASE_URL", "").rstrip("/")
    agent_llm_api_key = os.getenv("STD_AGENT_LLM_API_KEY", "")
    agent_llm_model = os.getenv("STD_AGENT_LLM_MODEL", "")
    agent_llm_timeout = _int("STD_AGENT_LLM_TIMEOUT", 25)

    # ---- Agent 向量模型（search_documents 语义召回，可选）----
    # OpenAI 兼容 {base}/embeddings；不配置时文档检索退化为纯关键词匹配
    agent_emb_base_url = os.getenv("STD_AGENT_EMB_BASE_URL", "").rstrip("/")
    agent_emb_api_key = os.getenv("STD_AGENT_EMB_API_KEY", "")
    agent_emb_model = os.getenv("STD_AGENT_EMB_MODEL", "")
    agent_emb_timeout = _int("STD_AGENT_EMB_TIMEOUT", 30)

    # ---- 测试可控日期（仅 STD_ENV=test 生效）----
    test_today = os.getenv("STD_TEST_TODAY", "")

    def validate(self) -> list[str]:
        """启动前校验，返回问题清单；有问题直接拒绝启动。"""
        problems: list[str] = []
        if self.env == "production":
            if not self.auth_enabled:
                problems.append("生产环境(STD_ENV=production)必须启用鉴权：请设置 STD_AUTH_ENABLED=1")
            if not self.auth_secret:
                problems.append("生产环境必须设置 STD_AUTH_SECRET（随机长字符串），禁止使用默认/示例密钥")
            if not self.db_password:
                problems.append("生产环境必须设置 STD_DB_PASSWORD，禁止使用空密码")
            if self.demo_mode:
                problems.append("生产环境禁止开启 STD_DEMO_MODE=1")
            if "demo" in self.db_name.lower():
                problems.append("正式环境禁止使用演示数据库（STD_DB_NAME 含 demo）")
            if _bool("STD_INCLUDE_DEMO_DATA", False):
                problems.append("正式环境禁止 STD_INCLUDE_DEMO_DATA=1（会引入模拟库存）")
            if "*" in self.cors_origins:
                problems.append("正式环境禁止 CORS 通配来源：请通过 STD_CORS_ORIGINS 指定前端允许域名")
        # 局域网/联调环境必须鉴权
        if self.env == "lan" and not self.auth_enabled:
            problems.append("团队联调环境(STD_ENV=lan)必须启用鉴权：请设置 STD_AUTH_ENABLED=1")
        # 未开启鉴权时禁止暴露到局域网（任何环境）
        if not self.auth_enabled and self.bind_host in ("0.0.0.0", "::"):
            problems.append(
                f"未开启鉴权时禁止监听 {self.bind_host}（会把服务暴露到局域网）；"
                "请使用 127.0.0.1 仅本机访问，或设置 STD_AUTH_ENABLED=1 后再对外监听")
        return problems


settings = Settings()

# 开发/测试环境未提供密钥时生成进程级随机密钥（重启后令牌全部失效，仅用于本地联调）
_effective_secret = settings.auth_secret
if settings.auth_enabled and not _effective_secret:
    if settings.env == "production":
        raise RuntimeError("生产环境缺少 STD_AUTH_SECRET，拒绝启动")
    _effective_secret = secrets.token_hex(32)
    print("[warn] 未设置 STD_AUTH_SECRET，已生成进程级随机密钥（重启后需重新登录），正式环境务必设置环境变量。")

AUTH_SECRET = _effective_secret
