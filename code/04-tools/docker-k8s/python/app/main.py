"""商品服务（Python 版），和 Java 版接口一模一样。

为什么探针路径也故意做成 /actuator/health/liveness 和 /actuator/health/readiness？
这样 K8s 的 yaml 两个语言可以用同一套写法，换语言只需要换镜像。
团队里统一探针路径是个好习惯，运维写模板时不用一个服务一个样。
"""

import os
import socket
import time

from fastapi import FastAPI, Query
from fastapi.responses import JSONResponse

# ---------- 配置全部来自环境变量 ----------
# 同一个镜像跑在不同环境，差别只在环境变量。K8s 里它们来自 ConfigMap 和 Secret。
VERSION = os.getenv("APP_VERSION", "1.0.0")
PROMO_BANNER = os.getenv("APP_PROMO_BANNER", "日常价")
LOW_STOCK_THRESHOLD = int(os.getenv("APP_LOW_STOCK_THRESHOLD", "10"))
DB_PASSWORD = os.getenv("APP_DB_PASSWORD", "")
WARMUP_SECONDS = int(os.getenv("APP_WARMUP_SECONDS", "3"))

# 在 K8s 里主机名就是 Pod 名，用来看请求落在哪个副本上
HOSTNAME = os.getenv("HOSTNAME") or socket.gethostname()

PRODUCTS = {
    "1001": {"name": "机械键盘", "price": 299, "stock": 8},
    "1002": {"name": "无线鼠标", "price": 99, "stock": 120},
}

app = FastAPI(title="product-service")

READY_AT = time.monotonic() + WARMUP_SECONDS
state = {"manual_off": False}


def traffic_status() -> tuple[bool, str | None]:
    """「能不能接客」：预热没完成、或者被手动下线，都算暂时不能接客。"""
    if time.monotonic() < READY_AT:
        return False, "warming_up"
    if state["manual_off"]:
        return False, "manual_off"
    return True, None


@app.get("/actuator/health/liveness")
def liveness():
    # 存活探针只回答「进程还活着、没卡死」。能执行到这里就说明事件循环在转。
    # 千万别在这里检查数据库：数据库一抖，K8s 会把所有 Pod 一起重启。
    return {"status": "UP"}


@app.get("/actuator/health/readiness")
def readiness():
    # 就绪探针失败只会让 K8s 暂时不往这个 Pod 转流量，不会重启它。
    ok, reason = traffic_status()
    if ok:
        return {"status": "UP"}
    return JSONResponse(status_code=503, content={"status": "OUT_OF_SERVICE", "reason": reason})


@app.get("/api/products/{pid}")
def product(pid: str):
    p = PRODUCTS.get(pid)
    if p is None:
        return JSONResponse(status_code=404, content={"error": "not_found", "id": pid})
    return {
        "id": pid,
        **p,
        "low_stock": p["stock"] < LOW_STOCK_THRESHOLD,
        "banner": PROMO_BANNER,
        "served_by": HOSTNAME,
        "version": VERSION,
        "lang": "python",
    }


@app.get("/api/info")
def info():
    return {
        "hostname": HOSTNAME,
        "version": VERSION,
        "lang": "python",
        "promo_banner": PROMO_BANNER,
        "low_stock_threshold": LOW_STOCK_THRESHOLD,
        # 密码只说「有没有配」，不回显内容
        "db_password_set": bool(DB_PASSWORD),
        # 注意：这里看到的是宿主机的核数。容器的 CPU 限额（docker --cpus、K8s limits.cpu）是按时间片配额限制的，
        # Python 感知不到，所以 uvicorn/gunicorn 开几个 worker 要按 limits 自己算，别按这个数开。
        "cpus": os.cpu_count(),
    }


@app.get("/api/work")
def work(ms: int = Query(100, ge=0)):
    """故意烧一会儿 CPU，用来演示 HPA 自动扩容。
    用普通 def（不是 async def），FastAPI 会放到线程池里跑，不会卡住其他请求。"""
    ms = min(ms, 2000)
    end = time.perf_counter() + ms / 1000
    x = 0
    while time.perf_counter() < end:
        x += 1
    return {"burned_ms": ms, "served_by": HOSTNAME, "checksum": x % 1000}


@app.post("/admin/ready")
def set_ready(value: bool):
    state["manual_off"] = not value
    return {"ready": value, "hostname": HOSTNAME}
