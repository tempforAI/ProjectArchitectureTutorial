"""通知的内部实现：订阅 OrderPlaced，给用户发短信。"""
from fastapi import APIRouter

from shop.order import OrderPlaced
from shop.shared import db, events
from shop.shared.reset import ResetRequested

router = APIRouter()
_sms_broken = False

with db.transaction() as c:
    c.execute("CREATE TABLE notification_sms (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id TEXT, text TEXT)")


def on_order_placed(event: OrderPlaced) -> None:
    """在后台线程、自己的事务里执行。这里抛异常，不会影响已经成功的下单"""
    if _sms_broken:
        print(f"[notification] 短信服务不可用，订单 {event.order_id} 的短信稍后重发")
        raise RuntimeError("短信服务不可用")
    text = f"您的订单 {event.order_id} 已创建，应付 {event.total} 元"
    with db.transaction() as c:
        c.execute("INSERT INTO notification_sms (user_id, text) VALUES (?, ?)", (event.user_id, text))
    print(f"[notification] 已给 {event.user_id} 发短信：{text}")


def _reset(_event=None) -> None:
    global _sms_broken
    _sms_broken = False
    with db.transaction() as c:
        c.execute("DELETE FROM notification_sms")


events.subscribe(OrderPlaced, on_order_placed)
events.subscribe(ResetRequested, _reset, sync=True)


@router.get("/notifications")
def notifications():
    return [f"给 {r['user_id']} 发短信：{r['text']}" for r in db.query("SELECT user_id, text FROM notification_sms ORDER BY id")]


@router.post("/admin/sms-broken")
def sms_broken(broken: bool):
    global _sms_broken
    _sms_broken = broken
    return {"smsBroken": broken}
