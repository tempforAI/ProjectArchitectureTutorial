"""
v5 新增：故障注入（混沌工程的最小版本）。让服务「变慢」或「直接报错」，用来演示上游的熔断和降级。
只为演示，生产环境不要留这种接口。
"""
from __future__ import annotations

import time

from .errors import ApiError

latency_ms = 0
fail = False


def apply() -> None:
    """每个业务接口开头调用一次"""
    if latency_ms > 0:
        time.sleep(latency_ms / 1000)
    if fail:
        raise ApiError(500, "模拟故障：库存服务出错")
