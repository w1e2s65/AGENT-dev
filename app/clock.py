"""统一时间来源：业务一律通过这里取日期/时间，测试时可用 STD_TEST_TODAY 固定日期。

- 生产/开发环境：系统真实时间。
- STD_ENV=test 且设置 STD_TEST_TODAY(YYYY-MM-DD) 时：日期固定为测试日期，
  时间取测试日期当天 12:00（保证 datetime 稳定可控）。
"""
from datetime import date, datetime, time

from .config import settings

_TEST_DATE: date | None = None

if settings.env == "test" and settings.test_today:
    try:
        _TEST_DATE = date.fromisoformat(settings.test_today)
    except ValueError:
        _TEST_DATE = None


def today() -> date:
    return _TEST_DATE or date.today()


def now() -> datetime:
    if _TEST_DATE is not None:
        return datetime.combine(_TEST_DATE, time(12, 0, 0))
    return datetime.now()


def today_str() -> str:
    return today().isoformat()
