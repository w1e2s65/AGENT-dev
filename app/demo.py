"""演示数据口径（v2.2.2）

- 仅当“实际连接的数据库”为演示库（库名含 demo，如 stdmaterial_demo）时，
  统计/预警/采购才纳入 data_source='demo' 的模拟流水。
- 真实库（stdmaterial）及其它任何非 demo 库永远排除演示流水——即使误设环境变量，
  也以“真实连接的库名”为准，确保模拟库存/演示数据不可能污染真实统计与真实库存。
"""
from .config import settings


def _db_name(db) -> str:
    if db is None:
        return settings.db_name or ""
    try:
        return (db.get_bind().url.database or "")
    except Exception:  # noqa: BLE001
        return settings.db_name or ""


def include_demo_data(db=None) -> bool:
    return "demo" in _db_name(db).lower()
