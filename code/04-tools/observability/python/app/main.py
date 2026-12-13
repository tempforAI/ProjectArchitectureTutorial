"""订单服务（Python 版）：和 Java 版接口、指标名、日志字段都保持一致，
同一个 Grafana 看板能同时展示两个服务。"""

import asyncio
import logging
import os
import random
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest
from pydantic import BaseModel, Field

from .telemetry import current_trace_id, setup_logging, setup_tracing

APP = os.getenv("APP_NAME", "order-python")
setup_tracing(APP)
setup_logging(APP)
log = logging.getLogger("order")
tracer = trace.get_tracer("order")

# ---------- 指标定义 ----------
# 名字和标签都和 Java 版（Micrometer 自动生成的）对齐，Grafana 里一条查询语句同时覆盖两个服务。
# 直方图的桶：请求耗时落在哪个区间，Prometheus 用它们算 P95、P99
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0)

HTTP_REQUESTS = Histogram(
    "http_server_requests_seconds", "HTTP 请求耗时",
    ["application", "method", "uri", "status", "outcome"], buckets=BUCKETS)
# Counter 会自动加上 _total 后缀，最终名字是 orders_placed_total
ORDERS = Counter("orders_placed", "创建订单的次数", ["application", "result"])
INFLIGHT = Gauge("orders_inflight", "正在处理中的订单数", ["application"])
INVENTORY_CHECK = Histogram("inventory_check_seconds", "查库存耗时", ["application"], buckets=BUCKETS)
PAYMENT_CHARGE = Histogram("payment_charge_seconds", "扣款耗时", ["application"], buckets=BUCKETS)

PRICES = {"1001": 299, "1002": 99}
chaos = {"error_rate": 0.0, "slow_ms": 0}

app = FastAPI(title=APP)
# 自动给每个 HTTP 请求创建一个 span（对应 Java 版 Spring 自动做的事）
# exclude_spans：不记录 ASGI 内部的 receive/send 小片段，链路图更干净
FastAPIInstrumentor.instrument_app(app, excluded_urls="metrics,health", exclude_spans=["receive", "send"])


def outcome_of(status: int) -> str:
    # 和 Spring 的 outcome 标签取值一致
    if status < 400:
        return "SUCCESS"
    if status < 500:
        return "CLIENT_ERROR"
    return "SERVER_ERROR"


@app.middleware("http")
async def record_http_metrics(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    route = request.scope.get("route")
    # 用路由模板（/api/orders/{id}）而不是真实路径（/api/orders/123）当标签，
    # 否则每个订单号都会产生一条新的时间序列，Prometheus 很快就被撑爆
    uri = route.path if route else "UNKNOWN"
    if uri not in ("/metrics", "/health"):
        HTTP_REQUESTS.labels(APP, request.method, uri, str(response.status_code),
                             outcome_of(response.status_code)).observe(time.perf_counter() - start)
    return response


class CreateOrder(BaseModel):
    sku: str
    qty: int = Field(gt=0)
    userId: str


@app.post("/api/orders")
async def create_order(req: CreateOrder):
    INFLIGHT.labels(APP).inc()
    try:
        price = PRICES.get(req.sku)
        if price is None:
            ORDERS.labels(APP, "failed").inc()
            log.warning("order rejected: unknown sku, sku=%s user=%s", req.sku, req.userId)
            return JSONResponse(status_code=404, content={"error": "unknown_sku", "trace_id": current_trace_id()})

        # 每个步骤：一个 span（链路） + 一个耗时直方图（指标）
        with tracer.start_as_current_span("inventory.check", attributes={"sku": req.sku}), \
                INVENTORY_CHECK.labels(APP).time():
            await asyncio.sleep(random.uniform(0.020, 0.040))

        with tracer.start_as_current_span("payment.charge"), PAYMENT_CHARGE.labels(APP).time():
            await asyncio.sleep(random.uniform(0.030, 0.060) + chaos["slow_ms"] / 1000)
            paid = random.random() >= chaos["error_rate"]

        if not paid:
            ORDERS.labels(APP, "failed").inc()
            log.error("order failed: payment declined, sku=%s qty=%s user=%s", req.sku, req.qty, req.userId)
            return JSONResponse(status_code=502, content={"error": "payment_failed", "trace_id": current_trace_id()})

        order_id = uuid.uuid4().hex[:8]
        ORDERS.labels(APP, "success").inc()
        log.info("order created, order_id=%s sku=%s qty=%s amount=%s user=%s",
                 order_id, req.sku, req.qty, price * req.qty, req.userId)
        return {"order_id": order_id, "sku": req.sku, "qty": req.qty, "amount": price * req.qty,
                "lang": "python", "trace_id": current_trace_id()}
    finally:
        INFLIGHT.labels(APP).dec()


@app.post("/admin/chaos")
def set_chaos(errorRate: float = 0.0, slowMs: int = 0):
    chaos["error_rate"] = min(max(errorRate, 0.0), 1.0)
    chaos["slow_ms"] = max(slowMs, 0)
    return {"error_rate": chaos["error_rate"], "slow_ms": chaos["slow_ms"]}


@app.get("/health")
def health():
    return {"status": "UP"}


@app.get("/metrics")
def metrics():
    # Prometheus 每隔 15 秒来这里拉一次，拿到的是所有指标的当前值（纯文本）
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
