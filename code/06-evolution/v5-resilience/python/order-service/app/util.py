"""几个小工具：金额统一成两位小数的 Decimal、时间统一成 ISO 字符串、计时"""
from __future__ import annotations

import time
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal


def money(v) -> Decimal:
    # SQLite 会把 DECIMAL 读成 float，这里统一转回精确的两位小数，算钱绝不能用 float
    return Decimal(str(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def iso(v) -> str | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v.isoformat()
    return str(v).replace(" ", "T")


def now() -> datetime:
    return datetime.now().replace(microsecond=0)


def ms_since(start: float) -> float:
    return round((time.perf_counter() - start) * 1000, 1)
