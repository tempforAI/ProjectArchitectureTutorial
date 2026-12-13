"""
CQRS + 事件溯源范例（Python 版，和 Java 版接口完全一致）。

写的一半（命令端）：POST /orders、/orders/{id}/pay|ship|cancel，产生事件，追加到事件存储。
读的一半（查询端）：GET /query/...，只读投影好的读模型。
事件溯源独有：GET /orders/{id}/history 看完整历史，GET /orders/{id}/state?version=N 回到过去。

启动：uvicorn app.main:app --port 8080
"""
import os
from typing import Callable

from fastapi import FastAPI
from pydantic import BaseModel

from .domain import NewEvent, Order
from .errors import ApiError
from .event_store import EventStore
from .projections import OrderListProjection, Projector, SalesStatsProjection

# 商品目录：演示用的固定数据。下单时把名字和单价「拍快照」写进事件，以后商品改价也不影响历史
CATALOG = {1: {"name": "机械键盘", "price": 399}, 2: {"name": "无线鼠标", "price": 129}, 3: {"name": "显示器", "price": 1299}}

store = EventStore(os.getenv("EVENT_FILE", "data/events.jsonl"))
order_list = OrderListProjection()
stats = SalesStatsProjection()
projector = Projector(store, [order_list, stats], int(os.getenv("PROJECTION_DELAY_MS", "0")))

app = FastAPI(title="CQRS + 事件溯源范例")


class LineRequest(BaseModel):
    productId: int
    quantity: int


class PlaceOrder(BaseModel):
    userId: str
    items: list[LineRequest] = []


class PayOrder(BaseModel):
    amount: int
    expectedVersion: int | None = None


class ShipOrder(BaseModel):
    trackingNo: str | None = None
    expectedVersion: int | None = None


class CancelOrder(BaseModel):
    reason: str | None = None
    expectedVersion: int | None = None


class Delay(BaseModel):
    ms: int


def _result(order_id: str, saved: list[dict]) -> dict:
    return {"orderId": order_id, "version": saved[-1]["version"], "events": [e["type"] for e in saved]}


def _history_or_404(order_id: str) -> list[dict]:
    history = store.load(order_id)
    if not history:
        raise ApiError(404, f"订单 {order_id} 不存在")
    return history


def _handle(order_id: str, expected_version: int | None, decide: Callable[[Order], list[NewEvent]]) -> dict:
    """四步套路：读历史 → 回放 → 决定 → 带版本号追加"""
    order = Order.replay(order_id, _history_or_404(order_id))
    # 调用方没带版本号，就用刚读到的版本；带了，就用调用方「以为」的版本，旧了会被拒绝
    expected = expected_version if expected_version is not None else order.version
    events = decide(order)
    return _result(order_id, store.append(order_id, expected, events))


# ---------------------------------------------------------------- 命令端（写）
# 注意这些接口都是普通 def：FastAPI 会放到线程池里跑，事件存储用线程锁保护

@app.post("/orders", status_code=201)
def place(cmd: PlaceOrder):
    lines = []
    for line in cmd.items:
        p = CATALOG.get(line.productId)
        if p is None or line.quantity <= 0:
            raise ApiError(422, f"商品 {line.productId} 不存在或数量不对")
        lines.append({"productId": line.productId, "name": p["name"], "price": p["price"],
                      "quantity": line.quantity, "subtotal": p["price"] * line.quantity})
    order_id = store.next_order_id()
    events = Order(order_id).place(cmd.userId, lines)
    return _result(order_id, store.append(order_id, 0, events))


@app.post("/orders/{order_id}/pay")
def pay(order_id: str, cmd: PayOrder):
    return _handle(order_id, cmd.expectedVersion, lambda o: o.pay(cmd.amount))


@app.post("/orders/{order_id}/ship")
def ship(order_id: str, cmd: ShipOrder):
    def decide(o: Order):
        if not cmd.trackingNo:
            raise ApiError(422, "发货要填快递单号")
        return o.ship(cmd.trackingNo)
    return _handle(order_id, cmd.expectedVersion, decide)


@app.post("/orders/{order_id}/cancel")
def cancel(order_id: str, cmd: CancelOrder):
    return _handle(order_id, cmd.expectedVersion, lambda o: o.cancel(cmd.reason or "用户取消"))


# ---------------------------------------------------------------- 事件溯源独有的两个能力

@app.get("/orders/{order_id}/history")
def history(order_id: str):
    """看一个订单的完整历史：每一步是什么、什么时候发生的"""
    return _history_or_404(order_id)


@app.get("/orders/{order_id}/state")
def state(order_id: str, version: int | None = None):
    """「时光机」：只回放前 version 个事件，得到订单在那个时刻的样子；不带 version 就是当前状态"""
    h = _history_or_404(order_id)
    up_to = len(h) if version is None else max(0, min(version, len(h)))
    return Order.replay(order_id, h[:up_to]).to_view()


# ---------------------------------------------------------------- 查询端（读）：只读读模型，从不碰事件存储

@app.get("/query/orders")
def query_orders(userId: str | None = None, status: str | None = None):
    return order_list.list(userId, status)


@app.get("/query/orders/{order_id}")
def query_order(order_id: str):
    row = order_list.rows.get(order_id)
    if row is None:
        # 注意：可能订单已经下成功了，只是读模型还没追上，所以提示要说清楚
        raise ApiError(404, f"读模型里还没有订单 {order_id}（可能还没投影到，稍后再查）")
    return row


@app.get("/query/stats")
def query_stats():
    return stats.view()


@app.get("/query/status")
def query_status():
    """读模型落后写模型多少个事件"""
    return projector.status()


# ---------------------------------------------------------------- 演示用的管理接口

@app.post("/admin/rebuild")
def rebuild():
    return projector.rebuild()


@app.post("/admin/projection-delay")
def set_delay(d: Delay):
    projector.delay_ms = d.ms
    return projector.status()


@app.get("/admin/events")
def events():
    return store.read_all()


@app.post("/admin/reset")
def reset():
    store.reset()
    projector.reset_all()
    return {"ok": True}


@app.get("/health")
def health():
    return {"status": "UP"}
