"""
企业服务总线（ESB）：所有系统之间的调用都经过它。它做四件事：

1. 路由：调用方只说「我要调 inventory.reserve」，总线查路由表，知道该转给哪个系统、哪个地址；
2. 协议转换：调用方说 JSON，ERP 只懂 XML，总线负责来回翻译；
3. 统一日志：每一次调用都记下来，在一个地方就能看全公司的调用情况；
4. 限流：同一时刻最多处理 BUS_WORKERS 个调用，其余排队。

好处是集中，坏处也是集中：总线慢了、挂了、配错了，所有系统一起受影响。
"""
import os
import threading
import time
import urllib.error
import urllib.request
from collections import deque

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from .xmlmsg import from_xml, to_xml

ERP_URL = os.environ.get("ERP_URL", "http://localhost:8002")
WORKERS = int(os.environ.get("BUS_WORKERS", "2"))

# 端点表：每个后端系统的地址。改这里，所有调用方立刻生效
DEFAULT_ENDPOINTS = {"erp": ERP_URL + "/erp"}
# 路由表：服务名 → 哪个系统、用什么协议、对方的操作名
ROUTES = {
    "inventory.getProduct": {"system": "erp", "protocol": "xml", "operation": "getProduct"},
    "inventory.reserve": {"system": "erp", "protocol": "xml", "operation": "reserve"},
    "inventory.release": {"system": "erp", "protocol": "xml", "operation": "release"},
}
FAULT_STATUS = {"NOT_FOUND": 404}

endpoints = dict(DEFAULT_ENDPOINTS)
messages: deque = deque(maxlen=50)
workers = threading.BoundedSemaphore(WORKERS)
state_lock = threading.Lock()
state = {"up": True, "waiting": 0, "maxWaiting": 0, "total": 0}

app = FastAPI(title="企业服务总线 ESB")


def log(service: str, source: str, target: str, started: float, status: int) -> None:
    ms = round((time.time() - started) * 1000)
    messages.append({"service": service, "convert": f"{source}→{target}", "ms": ms, "status": status})
    print(f"[bus] {service:<22} {source}→{target:<5} {status} {ms}ms", flush=True)


def forward_xml(url: str, operation: str, body: dict) -> tuple[int, dict]:
    """JSON → XML，发给后端；XML → JSON，还给调用方"""
    req = urllib.request.Request(url, data=to_xml(operation, body).encode(), method="POST",
                                 headers={"Content-Type": "application/xml"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, from_xml(resp.read().decode())[1]
    except urllib.error.HTTPError as e:              # 后端返回了 <fault>
        _, fault = from_xml(e.read().decode())
        return FAULT_STATUS.get(fault.get("code"), 502), {"error": fault.get("message"), "code": fault.get("code")}


@app.post("/bus/call/{service}")
async def call(service: str, request: Request):
    started = time.time()
    if not state["up"]:
        raise HTTPException(503, "总线不可用")
    route = ROUTES.get(service)
    if route is None:
        raise HTTPException(404, f"总线上没有这个服务：{service}")
    body = await request.json()
    return await _run(service, route, body, started)


def _blocking_call(service: str, route: dict, body: dict, started: float):
    with state_lock:
        state["waiting"] += 1
        state["maxWaiting"] = max(state["maxWaiting"], state["waiting"])
    acquired = workers.acquire(timeout=10)            # 工人都在忙，就排队等
    with state_lock:
        state["waiting"] -= 1
    if not acquired:
        log(service, "JSON", "XML", started, 503)
        return 503, {"error": "总线繁忙"}
    try:
        with state_lock:
            state["total"] += 1
        try:
            status, data = forward_xml(endpoints[route["system"]], route["operation"], body)
        except (urllib.error.URLError, OSError):
            status, data = 502, {"error": f"后端系统不可达：{route['system']}"}
        log(service, "JSON", "XML", started, status)
        return status, data
    finally:
        workers.release()


async def _run(service, route, body, started):
    from starlette.concurrency import run_in_threadpool
    status, data = await run_in_threadpool(_blocking_call, service, route, body, started)
    return JSONResponse(status_code=status, content=data)


@app.get("/bus/routes")
def routes():
    return {"endpoints": endpoints, "routes": ROUTES}


@app.put("/bus/endpoints/{system}")
async def change_endpoint(system: str, request: Request):
    """运行时改地址：不用重启、不用改任何调用方"""
    endpoints[system] = (await request.json())["url"]
    return {"system": system, "url": endpoints[system]}


@app.get("/bus/messages")
def get_messages(limit: int = 10):
    return list(messages)[-limit:]


@app.get("/bus/stats")
def stats():
    return {"workers": WORKERS, "maxWaiting": state["maxWaiting"], "total": state["total"], "up": state["up"]}


@app.post("/bus/admin/power")
def power(up: bool):
    state["up"] = up
    return {"up": up}


@app.post("/bus/admin/reset")
def reset():
    endpoints.clear()
    endpoints.update(DEFAULT_ENDPOINTS)
    messages.clear()
    state.update({"up": True, "waiting": 0, "maxWaiting": 0, "total": 0})
    return {"message": "总线已重置"}


@app.exception_handler(HTTPException)
async def http_error(_request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.detail})
