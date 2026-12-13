"""
限流、熔断、降级范例（Python / FastAPI 版）

对应正文：chapters/05-distributed/05-rate-limit-circuit-breaker.md

场景：商品详情页 GET /products/{id}。商品信息是自己的，「猜你喜欢」要调推荐服务。
推荐服务出问题时，不能把商品详情页一起拖垮：
- 超时：最多等 500 毫秒
- 熔断：失败多了就「跳闸」，一段时间内不再调用，直接走兜底
- 降级：兜底返回一份静态的热销榜；大促时还可以手动打开降级开关，干脆不调推荐服务
- 限流：秒杀接口 POST /flash-sale 用令牌桶限流，超出的请求直接返回 429

Java 版用 Resilience4j 的熔断器；Python 这里自己实现了一个行为相同的熔断器（也可以用 pybreaker、aiobreaker）。
"""
from __future__ import annotations

import asyncio
import time
from collections import deque

from fastapi import FastAPI
from fastapi.responses import JSONResponse

app = FastAPI(title="限流、熔断、降级范例（Python）")

TIMEOUT_SECONDS = 0.5
PRODUCTS = {1: {"name": "机械键盘", "price": 399}}
FALLBACK_RECOMMENDATIONS = ["热销：无线鼠标", "热销：显示器支架", "热销：USB 扩展坞"]   # 兜底：静态热销榜


# ---------------------------------------------------------------------------
# 熔断器：和 Resilience4j 的「按次数统计」模式行为一致
# ---------------------------------------------------------------------------
class CircuitBreaker:
    """
    三种状态：
      CLOSED   正常放行，记录最近 window 次调用的结果；至少有 min_calls 次、且失败率 >= threshold% 时跳闸
      OPEN     直接拒绝，不调用下游；open_seconds 秒后，下一次调用进入 HALF_OPEN
      HALF_OPEN 只放行 half_open_calls 个试探请求；它们的失败率 < threshold% 就恢复 CLOSED，否则再次 OPEN
    """

    def __init__(self, window=10, min_calls=5, threshold=50, open_seconds=3.0, half_open_calls=3):
        self.window, self.min_calls, self.threshold = window, min_calls, threshold
        self.open_seconds, self.half_open_calls = open_seconds, half_open_calls
        self.reset()

    def reset(self) -> None:
        self.state = "CLOSED"
        self.outcomes: deque[bool] = deque(maxlen=self.window)    # True = 失败
        self.opened_at = 0.0
        self.permits = 0

    def _transition(self, state: str) -> None:
        self.state = state
        self.outcomes = deque(maxlen=self.window)                 # 换状态时，统计清零
        if state == "OPEN":
            self.opened_at = time.monotonic()
        if state == "HALF_OPEN":
            self.permits = self.half_open_calls

    def try_acquire(self) -> bool:
        """调用下游之前问一下：能不能调？"""
        if self.state == "OPEN":
            if time.monotonic() - self.opened_at < self.open_seconds:
                return False                                      # 还在冷却：直接拒绝
            self._transition("HALF_OPEN")                         # 冷却结束：放几个试探请求过去
        if self.state == "HALF_OPEN":
            if self.permits == 0:
                return False                                      # 试探名额用完了，等结果
            self.permits -= 1
        return True

    def on_result(self, failed: bool) -> None:
        """调用结束后报告结果"""
        self.outcomes.append(failed)
        rate = 100 * sum(self.outcomes) / len(self.outcomes)
        if self.state == "HALF_OPEN" and len(self.outcomes) >= self.half_open_calls:
            self._transition("OPEN" if rate >= self.threshold else "CLOSED")
        elif self.state == "CLOSED" and len(self.outcomes) >= self.min_calls and rate >= self.threshold:
            self._transition("OPEN")

    def snapshot(self) -> dict:
        return {"state": self.state, "bufferedCalls": len(self.outcomes), "failedCalls": sum(self.outcomes)}


# ---------------------------------------------------------------------------
# 令牌桶：真实时间版（算法讲解见 algorithms/rate_limiter_demo.py）
# ---------------------------------------------------------------------------
class TokenBucket:
    def __init__(self, capacity: int, rate_per_second: float):
        self.capacity, self.rate = capacity, rate_per_second
        self.reset()

    def reset(self) -> None:
        self.tokens = float(self.capacity)
        self.last = time.monotonic()

    def try_acquire(self) -> bool:
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


breaker = CircuitBreaker()
flash_sale_bucket = TokenBucket(capacity=5, rate_per_second=1)   # 秒杀：最多攒 5 个令牌，每秒补 1 个
downstream_mode = "ok"            # 推荐服务的状态：ok 正常 / slow 很慢 / fail 报错
degrade_switch = False            # 降级开关：打开后不调推荐服务


class DownstreamError(Exception):
    pass


async def call_recommendation_service(product_id: int) -> list[str]:
    """模拟推荐服务。真实代码里这里是一次 HTTP / RPC 调用"""
    if downstream_mode == "slow":
        await asyncio.sleep(2)                 # 推荐服务卡住了（比如它的数据库慢查询）
    if downstream_mode == "fail":
        raise DownstreamError("推荐服务返回 500")
    return ["为你推荐：键帽套装", "为你推荐：腕托", "为你推荐：桌垫"]


@app.get("/products/{product_id}")
async def product_detail(product_id: int):
    product = {"productId": product_id, **PRODUCTS.get(product_id, {"name": "未知商品", "price": 0})}

    def fallback(source: str, reason: str) -> dict:
        return {**product, "recommendations": FALLBACK_RECOMMENDATIONS, "source": source, "reason": reason,
                "breakerState": breaker.state}

    if degrade_switch:
        return fallback("degraded", "降级开关已打开，不调用推荐服务")
    if not breaker.try_acquire():
        return fallback("fallback", "熔断器打开，直接走兜底，不调用推荐服务")
    try:
        recs = await asyncio.wait_for(call_recommendation_service(product_id), TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        breaker.on_result(failed=True)
        return fallback("fallback", "推荐服务超时，等了 500 毫秒")
    except DownstreamError:
        breaker.on_result(failed=True)
        return fallback("fallback", "推荐服务报错")
    breaker.on_result(failed=False)
    return {**product, "recommendations": recs, "source": "live", "reason": "", "breakerState": breaker.state}


@app.post("/flash-sale")
async def flash_sale():
    if not flash_sale_bucket.try_acquire():
        return JSONResponse({"message": "人太多了，请稍后再试"}, status_code=429)
    return {"message": "抢购成功"}


@app.post("/admin/downstream")
async def set_downstream(mode: str):
    global downstream_mode
    if mode not in ("ok", "slow", "fail"):
        return JSONResponse({"message": "mode 只能是 ok / slow / fail"}, status_code=400)
    downstream_mode = mode
    return {"downstreamMode": mode}


@app.post("/admin/degrade")
async def set_degrade(on: bool):
    global degrade_switch
    degrade_switch = on
    return {"degrade": on}


@app.get("/admin/breaker")
async def breaker_state():
    return breaker.snapshot()


@app.post("/admin/reset")
async def reset():
    global downstream_mode, degrade_switch
    breaker.reset()
    flash_sale_bucket.reset()
    downstream_mode, degrade_switch = "ok", False
    return {"message": "已重置"}
