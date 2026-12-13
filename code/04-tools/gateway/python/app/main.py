"""
API 网关范例（Python 手写版）

对应正文：chapters/04-tools/07-nginx-gateway.md

真实项目里很少有人自己手写网关（会直接用 Spring Cloud Gateway、Kong、APISIX、Envoy）。
这里用一百多行 Python 把网关「拆开给你看」：它本质上就是一个反向代理，
在「收到请求」和「转发给后端」之间插了一串过滤器。功能和 Java 版完全一致：

    1. 路由：按路径前缀决定转发给哪个服务，并去掉 /api 前缀
    2. 负载均衡：同一个服务有多个实例时轮流转发；某个实例连不上，GET 请求换下一个再试一次
    3. 鉴权：/api/orders 必须带合法 token，网关把 token 换成 X-User-Id 传给后端
    4. 限流：/api/orders 按用户做令牌桶限流（每秒 2 个，最多突发 4 个），计数放在 Redis
    5. 请求编号和访问日志：每个请求一个 X-Request-Id

过滤器执行顺序：请求编号 → 匹配路由 → 鉴权 → 限流 → 转发（带负载均衡和重试）
"""
from __future__ import annotations

import itertools
import logging
import os
import time
import uuid
from dataclasses import dataclass, field

import httpx
import redis.asyncio as redis
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s : %(message)s")
log = logging.getLogger("access")
logging.getLogger("httpx").setLevel(logging.WARNING)   # 不打印 httpx 自己的每条请求日志

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")

# 和 Java 版用同一张「token → 用户」表。真实项目里这里是 JWT 验签。
TOKEN_TO_USER = {"token-alice": "1001", "token-bob": "1002"}


# ---------------------------------------------------------------------------
# 路由表：对应 Java 版 application.yml 里的 routes
# ---------------------------------------------------------------------------
@dataclass
class Route:
    id: str
    prefix: str                     # 断言：路径是它，或者以「它/」开头，才匹配
    instances: list[str]            # 服务实例地址（4.8 节会改成从注册中心查）
    auth: bool = False              # 是否需要登录
    rate_limit: tuple[int, int] | None = None   # (每秒补充几个令牌, 桶容量)
    _rr: itertools.cycle = field(init=False, repr=False)

    def __post_init__(self):
        self._rr = itertools.cycle(range(len(self.instances)))   # 轮询计数器

    def next_instance(self) -> str:
        return self.instances[next(self._rr)]


ROUTES = [
    Route("product-route", "/api/products",
          [os.getenv("PRODUCT_1_URL", "http://localhost:9001"), os.getenv("PRODUCT_2_URL", "http://localhost:9002")]),
    Route("order-route", "/api/orders",
          [os.getenv("ORDER_1_URL", "http://localhost:9101")],
          auth=True, rate_limit=(2, 4)),
]


def match(path: str) -> Route | None:
    return next((r for r in ROUTES if path == r.prefix or path.startswith(r.prefix + "/")), None)


# ---------------------------------------------------------------------------
# 限流：令牌桶，和 Spring Cloud Gateway 的 RedisRateLimiter 是同一个思路
# 桶里最多 capacity 个令牌，每秒补充 rate 个；每个请求拿走 1 个，拿不到就拒绝（429）。
# 「算剩多少令牌 + 扣令牌」必须是原子的，所以写成 Lua 脚本在 Redis 里一次执行完。
# 放在 Redis 而不是网关内存里，是因为网关通常有多个实例，它们要共享同一个桶。
# ---------------------------------------------------------------------------
# 时间用 Redis 服务器的时钟（TIME 命令，精确到秒，和 Spring 一样），避免多个网关实例的本机时钟不一致。
# key 的格式和 Spring Cloud Gateway 完全一样，所以 Java 网关和 Python 网关共用同一个桶：
# 用户无论被 Nginx 分到哪个网关，限额都是同一份。
TOKEN_BUCKET_LUA = """
local tokens_key, ts_key = KEYS[1], KEYS[2]
local rate, capacity = tonumber(ARGV[1]), tonumber(ARGV[2])
local now = tonumber(redis.call('TIME')[1])
local ttl = math.floor(capacity / rate * 2)
local last_tokens = tonumber(redis.call('GET', tokens_key)) or capacity
local last_ts = tonumber(redis.call('GET', ts_key)) or 0
local filled = math.min(capacity, last_tokens + math.max(0, now - last_ts) * rate)
local allowed = 0
if filled >= 1 then
  filled = filled - 1
  allowed = 1
end
redis.call('SETEX', tokens_key, ttl, filled)
redis.call('SETEX', ts_key, ttl, now)
return { allowed, math.floor(filled) }
"""

r = redis.from_url(REDIS_URL, decode_responses=True)
bucket = r.register_script(TOKEN_BUCKET_LUA)


async def rate_limit(route_id: str, key: str, rate: int, capacity: int) -> tuple[bool, int]:
    prefix = f"request_rate_limiter.{{{route_id}.{key}}}"      # 例如 request_rate_limiter.{order-route.user:1002}
    try:
        allowed, remaining = await bucket(keys=[prefix + ".tokens", prefix + ".timestamp"], args=[rate, capacity])
        return bool(allowed), int(remaining)
    except redis.RedisError:
        # Redis 挂了时选择「放行」，不能因为限流组件故障把所有请求都拒掉（Spring 的默认行为也是放行）
        return True, -1


# ---------------------------------------------------------------------------
# 转发：真正的「反向代理」部分
# ---------------------------------------------------------------------------
client = httpx.AsyncClient(timeout=httpx.Timeout(3.0, connect=1.0))   # 和 Java 版一样：连接 1 秒，总共 3 秒
HOP_BY_HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "host", "content-length"}

app = FastAPI(title="API 网关（Python 手写版）")


def error(status: int, code: str, message: str, request_id: str, extra: dict | None = None) -> JSONResponse:
    return JSONResponse({"error": code, "message": message}, status_code=status,
                        headers={"X-Request-Id": request_id, "X-Gateway": "python-gateway", **(extra or {})})


@app.api_route("/{full_path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def gateway(full_path: str, request: Request):
    start = time.perf_counter()
    path = request.url.path

    # ① 全局过滤器：请求编号
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:8]
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP}
    headers["x-request-id"] = request_id
    client_ip = request.client.host if request.client else "unknown"
    # 告诉后端「真正的客户端是谁」（如果前面还有 Nginx，它已经加过一次了，这里接着往后追加）
    headers["x-forwarded-for"] = ", ".join(filter(None, [request.headers.get("x-forwarded-for"), client_ip]))

    resp = await handle(path, request, headers, request_id, client_ip)
    log.info("%s %s %s -> %s (%d ms)", request_id, request.method, path, resp.status_code,
             (time.perf_counter() - start) * 1000)
    return resp


async def handle(path: str, request: Request, headers: dict, request_id: str, client_ip: str) -> Response:
    # ② 断言：匹配路由
    route = match(path)
    if route is None:
        return error(404, "not_found", f"没有匹配 {path} 的路由", request_id)

    # ③ 鉴权过滤器（只对需要登录的路由生效）
    user_id = None
    headers.pop("x-user-id", None)                      # 不相信客户端自己带的 X-User-Id
    if route.auth:
        auth = request.headers.get("authorization", "")
        token = auth[7:] if auth.startswith("Bearer ") else None
        user_id = TOKEN_TO_USER.get(token) if token else None
        if user_id is None:
            return error(401, "unauthorized", "未登录或 token 无效，请在请求头带上 Authorization: Bearer <token>",
                         request_id)
        headers.pop("authorization", None)              # 后端不需要原始 token
        headers["x-user-id"] = user_id

    # ④ 限流过滤器：登录了按用户限，没登录按 IP 限
    extra = {}
    if route.rate_limit:
        key = f"user:{user_id}" if user_id else f"ip:{client_ip}"
        allowed, remaining = await rate_limit(route.id, key, *route.rate_limit)
        extra["X-RateLimit-Remaining"] = str(remaining)
        extra["X-RateLimit-Replenish-Rate"] = str(route.rate_limit[0])
        extra["X-RateLimit-Burst-Capacity"] = str(route.rate_limit[1])
        if not allowed:
            return error(429, "too_many_requests", "请求太频繁，请稍后再试", request_id, extra)

    # ⑤ 去掉前缀：/api/orders → /orders
    downstream_path = path[len("/api"):]
    body = await request.body()

    # ⑥ 负载均衡 + 重试：GET 请求遇到连不上的实例，换下一个再试一次
    attempts = 2 if request.method == "GET" else 1
    last_err = None
    for _ in range(attempts):
        target = route.next_instance()
        try:
            up = await client.request(request.method, target + downstream_path, params=request.query_params,
                                      headers=headers, content=body)
            out_headers = {k: v for k, v in up.headers.items() if k.lower() not in HOP_BY_HOP}
            out_headers.update(extra)
            out_headers["X-Request-Id"] = request_id
            out_headers["X-Gateway"] = "python-gateway"
            return Response(up.content, status_code=up.status_code, headers=out_headers)
        except httpx.TimeoutException:
            return error(504, "gateway_timeout", f"{route.id} 响应超时", request_id)
        except httpx.TransportError as e:   # 连接被拒绝等：这个实例可能挂了
            last_err = e
    return error(503, "service_unavailable", f"{route.id} 的实例都连不上：{last_err!r}", request_id)
