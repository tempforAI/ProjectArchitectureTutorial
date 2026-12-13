"""
API 网关（Python 版）：外部请求的唯一入口。前端和支付平台只知道网关的地址，不知道后面拆成了几个服务。

Java 版用现成的 Spring Cloud Gateway，路由写在配置文件里。Python 生态没有同等地位的网关框架，
生产上一般直接用 Nginx、APISIX、Kong 这类独立网关。这里用 FastAPI + httpx 写一个简化版，
把网关最核心的几件事讲清楚：按路径路由、超时、请求 id，以及 v5 新增的限流。
"""
from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass

import httpx
import redis.asyncio as aioredis
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("gateway")
logging.getLogger("httpx").setLevel(logging.WARNING)      # httpx 每个请求都打一行，太吵

PRODUCT_URL = os.getenv("PRODUCT_URL", "http://localhost:8001")
ORDER_URL = os.getenv("ORDER_URL", "http://localhost:8002")
INVENTORY_URL = os.getenv("INVENTORY_URL", "http://localhost:8003")
RECOMMENDATION_URL = os.getenv("RECOMMENDATION_URL", "http://localhost:8004")
LEGACY_URL = os.getenv("LEGACY_URL", "http://localhost:8090")


@dataclass
class Route:
    name: str
    prefixes: list[str]
    upstream: str
    methods: set[str] | None = None        # None 表示所有方法
    rate: float = 0                        # 限流：令牌桶每秒补充多少个令牌，0 表示不限流
    burst: int = 0                         # 限流：桶里最多攒多少个令牌（允许的瞬间突发量）
    set_path: str | None = None            # 转发时把路径整个换成这个


# 路由表：从上往下匹配，第一个匹配上的生效。
ROUTES = [
    # v5 新增：两条限流路由，要排在 order-service 前面。
    # 普通下单：令牌桶每秒放 ORDER_RATE 个令牌，桶里最多攒 ORDER_BURST 个；
    # 拿不到令牌的请求直接返回 429 Too Many Requests，根本不会到订单服务。
    Route("order-create", ["/orders"], ORDER_URL, methods={"POST"},
          rate=float(os.getenv("ORDER_RATE", "20")), burst=int(os.getenv("ORDER_BURST", "40"))),
    # 秒杀：后面是 Redis，扛得住的量大得多，所以阈值也高得多
    Route("seckill", ["/seckill"], ORDER_URL,
          rate=float(os.getenv("SECKILL_RATE", "500")), burst=int(os.getenv("SECKILL_BURST", "1000"))),
    # 和 v4 一样
    Route("legacy-monolith", ["/products/ranking"], LEGACY_URL),
    Route("product-service", ["/products"], PRODUCT_URL),
    Route("order-service", ["/orders", "/payments", "/users", "/admin", "/stats"], ORDER_URL),
    # v5 新增：故障注入入口，只为演示熔断和降级。生产环境绝对不要这样暴露
    Route("chaos-inventory", ["/chaos/inventory"], INVENTORY_URL, set_path="/chaos"),
    Route("chaos-recommendation", ["/chaos/recommendation"], RECOMMENDATION_URL, set_path="/chaos"),
]
# 注意：仍然没有 /inventory 和 /recommendations 的路由，这两个服务只给内部调用

# 令牌桶限流（和 Spring Cloud Gateway 的 RedisRateLimiter 是同一个算法）。
# 桶放在 Redis 里，网关有多台时大家共用一个桶；整段脚本原子执行，并发请求不会多拿令牌。
TOKEN_BUCKET = """
local rate = tonumber(ARGV[1])
local capacity = tonumber(ARGV[2])
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000
local b = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = tonumber(b[1]) or capacity
local ts = tonumber(b[2]) or now
tokens = math.min(capacity, tokens + (now - ts) * rate)   -- 按流逝的时间补令牌，最多补满
local allowed = 0
if tokens >= 1 then
  tokens = tokens - 1
  allowed = 1
end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'ts', now)
redis.call('EXPIRE', KEYS[1], math.ceil(capacity / rate) * 2)
return {allowed, math.floor(tokens)}
"""
redis_client = aioredis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
token_bucket = redis_client.register_script(TOKEN_BUCKET)

# 连后面的服务最多等 0.5 秒，后面的服务 5 秒不回就返回 504，不让请求一直挂着
client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=0.5), limits=httpx.Limits(max_connections=500))
app = FastAPI(title="API 网关", docs_url=None, redoc_url=None, openapi_url=None)

# 这些「逐跳」请求头只对一段连接有效，不能原样转发
HOP_BY_HOP = {"host", "connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
              "proxy-authorization", "proxy-authenticate", "content-length"}


def match(path: str, method: str) -> Route | None:
    for route in ROUTES:
        if route.methods and method not in route.methods:
            continue
        for p in route.prefixes:
            if path == p or path.startswith(p + "/"):
                return route
    return None


async def allowed(route: Route) -> tuple[bool, int]:
    """按路由分桶：整个下单接口共用一个桶。真实系统里通常再叠一层按用户或按 IP 的桶"""
    ok, remaining = await token_bucket(keys=[f"rate:{route.name}"], args=[route.rate, route.burst])
    return ok == 1, remaining


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(path: str, request: Request):
    path = "/" + path
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:8]
    route = match(path, request.method)
    start = time.perf_counter()
    if route is None:
        resp = JSONResponse({"error": "没有这个接口"}, status_code=404)
    else:
        ok, remaining = (True, -1) if route.rate <= 0 else await allowed(route)
        if not ok:
            resp = JSONResponse({"error": "请求太多，请稍后再试"}, status_code=429)
        else:
            resp = await forward(route, path, request, request_id)
        if remaining >= 0:
            resp.headers["x-ratelimit-remaining"] = str(remaining)
    resp.headers["x-request-id"] = request_id
    log.info("[%s] %s %s -> %s %s %dms", request_id, request.method, path, route.name if route else "-",
             resp.status_code, (time.perf_counter() - start) * 1000)
    return resp


async def forward(route: Route, path: str, request: Request, request_id: str) -> Response:
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP}
    headers["x-request-id"] = request_id        # 带给后面的服务，日志里就能按这个 id 串起来
    try:
        r = await client.request(request.method, route.upstream + (route.set_path or path),
                                 params=request.query_params, content=await request.body(), headers=headers)
    except httpx.TimeoutException:
        return JSONResponse({"error": f"{route.name} 响应超时"}, status_code=504)
    except httpx.HTTPError:
        return JSONResponse({"error": f"{route.name} 暂时不可用"}, status_code=502)
    # date、server 由网关自己的服务器加，不去掉的话响应里会出现两份
    out_headers = {k: v for k, v in r.headers.items() if k.lower() not in HOP_BY_HOP | {"date", "server"}}
    return Response(content=r.content, status_code=r.status_code, headers=out_headers)
