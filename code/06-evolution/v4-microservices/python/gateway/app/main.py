"""
API 网关（Python 版）：外部请求的唯一入口。前端和支付平台只知道网关的地址，不知道后面拆成了几个服务。

Java 版用现成的 Spring Cloud Gateway，路由写在配置文件里。Python 生态没有同等地位的网关框架，
生产上一般直接用 Nginx、APISIX、Kong 这类独立网关。这里用 FastAPI + httpx 写一个几十行的简化版，
把网关最核心的三件事讲清楚：按路径路由、超时、请求 id。
"""
from __future__ import annotations

import logging
import os
import time
import uuid

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("gateway")
logging.getLogger("httpx").setLevel(logging.WARNING)      # httpx 每个请求都打一行，太吵

PRODUCT_URL = os.getenv("PRODUCT_URL", "http://localhost:8001")
ORDER_URL = os.getenv("ORDER_URL", "http://localhost:8002")
LEGACY_URL = os.getenv("LEGACY_URL", "http://localhost:8090")

# 路由表：从上往下匹配，第一个匹配上的生效。
# 绞杀者模式：还没迁出来的功能继续转给旧单体。热销榜（v2 做的）这一版还没拆，
# 所以 /products/ranking 要排在 /products 前面，转给旧系统。旧系统没启动时这个接口会返回 502，这是预期的。
# 注意：没有 /inventory 的路由。库存服务只给内部服务调用，外面访问不到。
ROUTES = [
    ("legacy-monolith", ["/products/ranking"], LEGACY_URL),
    ("product-service", ["/products"], PRODUCT_URL),
    ("order-service", ["/orders", "/payments", "/users", "/admin", "/stats"], ORDER_URL),
]

# 连后面的服务最多等 0.5 秒，后面的服务 5 秒不回就返回 504，不让请求一直挂着
client = httpx.AsyncClient(timeout=httpx.Timeout(5.0, connect=0.5))
app = FastAPI(title="API 网关", docs_url=None, redoc_url=None, openapi_url=None)

# 这些「逐跳」请求头只对一段连接有效，不能原样转发
HOP_BY_HOP = {"host", "connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
              "proxy-authorization", "proxy-authenticate", "content-length"}


def match(path: str):
    for name, prefixes, upstream in ROUTES:
        for p in prefixes:
            if path == p or path.startswith(p + "/"):
                return name, upstream
    return None, None


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "DELETE", "PATCH"])
async def proxy(path: str, request: Request):
    path = "/" + path
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:8]
    name, upstream = match(path)
    start = time.perf_counter()
    if upstream is None:
        resp = JSONResponse({"error": "没有这个接口"}, status_code=404)
    else:
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP}
        headers["x-request-id"] = request_id        # 带给后面的服务，日志里就能按这个 id 串起来
        try:
            r = await client.request(request.method, upstream + path, params=request.query_params,
                                     content=await request.body(), headers=headers)
            # date、server 由网关自己的服务器加，不去掉的话响应里会出现两份
            out_headers = {k: v for k, v in r.headers.items() if k.lower() not in HOP_BY_HOP | {"date", "server"}}
            resp = Response(content=r.content, status_code=r.status_code, headers=out_headers)
        except httpx.TimeoutException:
            resp = JSONResponse({"error": f"{name} 响应超时"}, status_code=504)
        except httpx.HTTPError:
            resp = JSONResponse({"error": f"{name} 暂时不可用"}, status_code=502)
    resp.headers["x-request-id"] = request_id
    log.info("[%s] %s %s -> %s %s %dms", request_id, request.method, path, name or "-", resp.status_code,
             (time.perf_counter() - start) * 1000)
    return resp
