"""
API 网关（Python 版）。所有外部请求都先到这里，再按路径转发给后面的服务。

Java 版用的是现成的 Spring Cloud Gateway，只需要写配置。Python 生态里没有同样流行的网关框架，
生产环境一般直接用 Nginx、Kong、APISIX 或云厂商的 API 网关。这里用几十行代码写一个「迷你网关」，
让你看清楚网关到底做了什么：按路径路由、去掉前缀、给请求编号、转发、记录耗时。
"""
import logging
import os
import time
import uuid

import httpx
from fastapi import FastAPI, Request, Response

# 路由表：路径前缀 → 服务地址。真实项目里从注册中心（Nacos 等）按服务名查地址，并做负载均衡
ROUTES = {
    "/api/orders": os.getenv("ORDER_URL", "http://localhost:8081"),
    "/api/inventory": os.getenv("INVENTORY_URL", "http://localhost:8082"),
}

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s gateway %(message)s")
log = logging.getLogger(__name__)

app = FastAPI(title="API 网关")
client = httpx.AsyncClient(timeout=10)


@app.api_route("/api/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def proxy(path: str, request: Request):
    full = "/api/" + path
    target = next((url for prefix, url in ROUTES.items() if full == prefix or full.startswith(prefix + "/")), None)
    if target is None:
        return Response('{"detail":"没有匹配的路由"}', status_code=404, media_type="application/json")

    # 给每个请求编一个号，一路传给后面的服务，出问题时靠它把各个服务的日志串起来
    request_id = request.headers.get("X-Request-Id") or uuid.uuid4().hex[:8]
    downstream_path = full[len("/api"):]          # 去掉 /api 前缀（相当于 Spring Cloud Gateway 的 StripPrefix=1）
    start = time.time()
    log.info("[%s] → %s %s", request_id, request.method, full)
    try:
        resp = await client.request(request.method, target + downstream_path, params=request.query_params,
                                    content=await request.body(),
                                    headers={"Content-Type": request.headers.get("Content-Type", "application/json"),
                                             "X-Request-Id": request_id})
    except httpx.TransportError:
        # 后面的服务整个挂了：网关返回 502，而不是把连接错误甩给用户
        log.info("[%s] ← 502 后端服务不可用", request_id)
        return Response('{"detail":"后端服务不可用"}', status_code=502, media_type="application/json",
                        headers={"X-Request-Id": request_id})
    log.info("[%s] ← %s 耗时 %d ms", request_id, resp.status_code, (time.time() - start) * 1000)
    return Response(resp.content, status_code=resp.status_code, media_type=resp.headers.get("content-type"),
                    headers={"X-Request-Id": request_id})


@app.get("/health")
def health():
    return {"service": "gateway", "status": "UP"}
