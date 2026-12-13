"""
订单聚合根（写模型）。

它有两类方法，一定要分清：
  决定（place / pay / ship / cancel）：检查业务规则，规则通过就「返回」要产生的事件，自己不改状态。
  应用（apply）：把一个已经发生的事件套到自己身上，只改状态，不做任何检查。

为什么 apply 不做检查？因为事件是已经发生的事实，回放历史时不能因为「今天的规则变了」就拒绝昨天的事实。
"""
from .errors import ApiError

NewEvent = tuple[str, dict]


class Order:
    def __init__(self, order_id: str):
        self.id = order_id
        self.status = "NEW"
        self.user_id: str | None = None
        self.total = 0
        self.items: list[dict] = []
        self.version = 0

    @classmethod
    def replay(cls, order_id: str, history: list[dict]) -> "Order":
        """事件溯源的核心：拿到一串历史事件，从空白状态开始一个个 apply，就得到当前状态"""
        o = cls(order_id)
        for e in history:
            o.apply(e)
        return o

    # ------------------------------------------------------------------ 决定

    def place(self, user_id: str, lines: list[dict]) -> list[NewEvent]:
        if self.status != "NEW":
            raise ApiError(409, "订单已存在")
        if not lines:
            raise ApiError(422, "订单里至少要有一件商品")
        total = sum(line["subtotal"] for line in lines)
        return [("OrderPlaced", {"userId": user_id, "items": lines, "total": total})]

    def pay(self, amount: int) -> list[NewEvent]:
        if self.status != "PLACED":
            raise ApiError(422, f"当前状态是 {self.status}，只有 PLACED 的订单能付款")
        if amount != self.total:
            raise ApiError(422, f"付款金额 {amount} 和订单金额 {self.total} 不一致")
        return [("OrderPaid", {"amount": amount})]

    def ship(self, tracking_no: str) -> list[NewEvent]:
        if self.status != "PAID":
            raise ApiError(422, f"当前状态是 {self.status}，只有已付款的订单能发货")
        return [("OrderShipped", {"trackingNo": tracking_no})]

    def cancel(self, reason: str) -> list[NewEvent]:
        if self.status not in ("PLACED", "PAID"):
            raise ApiError(422, f"当前状态是 {self.status}，不能取消")
        # 已付款的订单取消时要退款：退款金额也写进事件，读模型不用再去猜
        refund = self.total if self.status == "PAID" else 0
        return [("OrderCancelled", {"reason": reason, "refund": refund})]

    # ------------------------------------------------------------------ 应用

    def apply(self, e: dict) -> None:
        t, d = e["type"], e["data"]
        if t == "OrderPlaced":
            self.status, self.user_id, self.total, self.items = "PLACED", d["userId"], d["total"], list(d["items"])
        elif t == "OrderPaid":
            self.status = "PAID"
        elif t == "OrderShipped":
            self.status = "SHIPPED"
        elif t == "OrderCancelled":
            self.status = "CANCELLED"
        # 不认识的事件类型直接跳过：老代码读到新事件时不会崩
        self.version = e["version"]

    def to_view(self) -> dict:
        return {"orderId": self.id, "status": self.status, "userId": self.user_id,
                "total": self.total, "items": self.items, "version": self.version}
