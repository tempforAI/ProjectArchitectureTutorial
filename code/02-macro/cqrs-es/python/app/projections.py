"""
查询端：投影和投影器。

投影：把事件流「翻译」成某一种读模型。一个系统可以有很多个投影，每个都为一种查询需求量身定做。
投影器：把事件存储里的新事件，一个个喂给所有投影。
"""
import queue
import threading
import time

from .event_store import EventStore


class OrderListProjection:
    """
    读模型一：订单列表（给「我的订单」页面用）。
    它是一张「已经算好」的表：每个订单一行，查询时不用回放事件，也不用关联任何表。
    真实项目里这张表通常放在 MySQL、Elasticsearch 或 Redis 里，这里用内存 dict 代替。
    """
    name = "order-list"

    def __init__(self):
        self.rows: dict[str, dict] = {}

    def reset(self):
        self.rows.clear()

    def apply(self, e: dict):
        d = e["data"]
        if e["type"] == "OrderPlaced":
            self.rows[e["orderId"]] = {
                "orderId": e["orderId"],
                "userId": d["userId"],
                "status": "PLACED",
                "total": d["total"],
                "itemCount": sum(i["quantity"] for i in d["items"]),
                "summary": "、".join(i["name"] for i in d["items"]),
                "updatedAt": e["occurredAt"],
            }
            return
        row = self.rows.get(e["orderId"])
        if row is None:
            return
        if e["type"] == "OrderPaid":
            row["status"] = "PAID"
        elif e["type"] == "OrderShipped":
            row["status"] = "SHIPPED"
            row["trackingNo"] = d["trackingNo"]
        elif e["type"] == "OrderCancelled":
            row["status"] = "CANCELLED"
        row["updatedAt"] = e["occurredAt"]

    def list(self, user_id: str | None, status: str | None) -> list[dict]:
        return sorted((r for r in self.rows.values()
                       if (user_id is None or r["userId"] == user_id) and (status is None or r["status"] == status)),
                      key=lambda r: r["orderId"])


class SalesStatsProjection:
    """
    读模型二：销售统计（给运营后台看板用）。
    和订单列表吃的是同一条事件流，但只关心钱和销量。每种查询有自己的模型，谁也不用迁就谁。
    """
    name = "sales-stats"

    def __init__(self):
        self.reset()

    def reset(self):
        self.paid_orders = self.cancelled_orders = self.revenue = self.refunded = 0
        self.sold: dict[str, int] = {}
        # 只是投影内部的「草稿」：付款事件里没有商品明细，要从下单事件里记下来
        self.items_by_order: dict[str, list[dict]] = {}

    def apply(self, e: dict):
        t, d = e["type"], e["data"]
        if t == "OrderPlaced":
            self.items_by_order[e["orderId"]] = d["items"]
        elif t == "OrderPaid":
            self.paid_orders += 1
            self.revenue += d["amount"]
            self._add_sold(e["orderId"], 1)
        elif t == "OrderCancelled":
            self.cancelled_orders += 1
            if d["refund"] > 0:
                # 付过款又取消：钱退回去，销量也减回去
                self.paid_orders -= 1
                self.revenue -= d["refund"]
                self.refunded += d["refund"]
                self._add_sold(e["orderId"], -1)

    def _add_sold(self, order_id: str, sign: int):
        for i in self.items_by_order.get(order_id, []):
            self.sold[i["name"]] = self.sold.get(i["name"], 0) + sign * i["quantity"]

    def view(self) -> dict:
        top = sorted(((k, v) for k, v in self.sold.items() if v > 0), key=lambda kv: (-kv[1], kv[0]))
        return {"paidOrders": self.paid_orders, "cancelledOrders": self.cancelled_orders,
                "revenue": self.revenue, "refunded": self.refunded, "soldByProduct": dict(top)}


class Projector:
    """
    投影器。关键设计：
      1. 异步：写入方把事件丢进队列就走，投影在后台线程慢慢算，读模型会「晚一点」，这就是最终一致。
      2. 记位置：position 记住处理到了第几号事件，重复收到旧事件就跳过，天然幂等。
      3. 可重建：读模型随时可以清空，从第 1 号事件重新回放一遍。
    """

    def __init__(self, store: EventStore, projections: list, delay_ms: int):
        self.store = store
        self.projections = projections
        self.delay_ms = delay_ms
        self.position = 0
        self._queue: queue.Queue = queue.Queue()
        self._lock = threading.RLock()
        # 启动时先把历史事件全部回放一遍：读模型在内存里，重启就丢了，但事件还在，随时能算回来
        self.rebuild()
        store.subscribe(self._queue.put)
        threading.Thread(target=self._loop, name="projector", daemon=True).start()

    def _loop(self):
        while True:
            e = self._queue.get()
            if self.delay_ms > 0:
                time.sleep(self.delay_ms / 1000)
            self._handle(e)

    def _handle(self, e: dict):
        with self._lock:
            if e["seq"] <= self.position:
                return  # 已经处理过（比如重建时已经回放到了），跳过
            for p in self.projections:
                p.apply(e)
            self.position = e["seq"]

    def rebuild(self) -> dict:
        """清空所有读模型，从头回放全部事件"""
        with self._lock:
            start = time.perf_counter()
            for p in self.projections:
                p.reset()
            self.position = 0
            events = self.store.read_all()
            for e in events:
                for p in self.projections:
                    p.apply(e)
                self.position = e["seq"]
            return {"replayed": len(events), "elapsedMs": round((time.perf_counter() - start) * 1000, 1),
                    "projections": [p.name for p in self.projections]}

    def status(self) -> dict:
        with self._lock:
            head = self.store.head()
            return {"storeHead": head, "projectedUpTo": self.position, "lag": head - self.position,
                    "delayMs": self.delay_ms}

    def reset_all(self):
        """演示用：清空事件后，投影也从零开始"""
        with self._lock:
            while not self._queue.empty():
                self._queue.get_nowait()
            for p in self.projections:
                p.reset()
            self.position = 0
